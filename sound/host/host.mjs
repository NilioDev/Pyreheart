// The sound host: runs the Klankwerk soundscape engine outside a browser.
//
// Klankwerk is written for the browser's sound system (the Web Audio API).
// This program gives it the same sound system in Node, so the engine, its
// instruments and its moods run here unchanged. The game starts this program
// in the background and tells it what the world is like; it never has to
// know how the sound is made.
//
// Two ways to run it:
//
//   node host.mjs <klankwerk folder>
//       Play live. Reads commands from standard input, one JSON object per
//       line, and writes what happens to standard output, one JSON object
//       per line. Add --silent to run without a sound device (for tests).
//
//   node host.mjs <klankwerk folder> --render <script.json> <out.wav>
//       Play a script of timed commands and write the sound to a file,
//       faster than real time. Add --seed <number> to get the same result
//       every time.
//
// Commands (the "do" field says which):
//   {"do":"play","mood":"dark-forest","variation":1,"fade":5}
//   {"do":"tension","level":"calm"}        calm, uneasy, danger, or null for the mood's own course
//   {"do":"night","on":true}
//   {"do":"inside","on":true}
//   {"do":"weather","id":"rain","amount":0.6}   amount 0 or null switches it off
//   {"do":"trigger","id":"thunder"}        one sound right now, such as a thunder clap
//   {"do":"volume","value":0.8}
//   {"do":"stop","fade":3}
//   {"do":"state"}                         answer with what is playing now
//   {"do":"quit"}
//
// In a script every command also has "at": the second at which it happens.

import fs from 'node:fs';
import path from 'node:path';
import readline from 'node:readline';
import vm from 'node:vm';
import { AudioContext, OfflineAudioContext } from 'node-web-audio-api';

const CROSSFADE_SECONDS = 5; // one mood fades into the next over this long
const LINGER_SECONDS = 1.5; // a new mood must be wanted this long before the music turns to it
const ATTEND_SECONDS = 0.1; // how often the live host looks whether it is time to change mood
const RENDER_RATE = 44100; // samples per second of a rendered file
const RENDER_TICK_SECONDS = 0.2; // how often the engine plans ahead while rendering

// ----- Loading Klankwerk -----

/**
 * Load the engine, the instruments and the moods, in the order Klankwerk needs.
 *
 * ``clock`` holds the timers and the wall clock that Klankwerk gets to use.
 * Live these are the real ones. While rendering they follow the time of the
 * sound instead (see ``soundClock``), so a file renders the same way however
 * fast the computer is.
 */
function loadKlankwerk(folder, clock) {
  const order = JSON.parse(fs.readFileSync(path.join(folder, 'load-order.json'), 'utf8'));
  globalThis.window = globalThis; // Klankwerk's files expect the browser's name for "everything"
  const names = Object.keys(clock);
  for (const file of order.files) {
    const code = fs.readFileSync(path.join(folder, file), 'utf8');
    // Each file runs inside a function whose arguments stand in for the timers.
    const run = vm.runInThisContext(`(function (${names.join(', ')}) {${code}\n})`, { filename: file });
    run(...names.map((name) => clock[name]));
  }
  return { K: globalThis.Klankwerk, version: order.version || null };
}

const REAL_CLOCK = { setTimeout, clearTimeout, setInterval, clearInterval, Date };

/**
 * Timers and a clock that follow the time of the sound, for rendering.
 * ``advance(seconds)`` moves the clock on and runs every timer that is due.
 */
function soundClock() {
  let now = 0; // seconds of sound rendered so far
  let nextId = 1;
  const timers = new Map(); // id -> { at, run, every }
  const add = (run, ms, every) => {
    timers.set(nextId, { at: now + Math.max(0, ms || 0) / 1000, run, every });
    return nextId++;
  };
  const remove = (id) => timers.delete(id);
  return {
    clock: {
      setTimeout: (run, ms) => add(run, ms, null),
      clearTimeout: remove,
      setInterval: (run, ms) => add(run, ms, Math.max(1, ms) / 1000),
      clearInterval: remove,
      Date: { now: () => Math.round(now * 1000) },
    },
    advance(seconds) {
      now = seconds;
      // A timer may set new timers that are due at once; a limit keeps this from running forever.
      for (let round = 0; round < 10000; round++) {
        let due = null;
        for (const [id, timer] of timers) {
          if (timer.at <= now && (!due || timer.at < due.timer.at)) due = { id, timer };
        }
        if (!due) return;
        if (due.timer.every) due.timer.at += due.timer.every;
        else timers.delete(due.id);
        due.timer.run();
      }
    },
  };
}

/** Replace the dice of JavaScript by dice that roll the same every time. */
function seedRandom(seed) {
  let state = seed >>> 0 || 1;
  Math.random = () => {
    // mulberry32: small, fast, good enough for music
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ----- The player: one world, one mood at a time -----

/**
 * Plays moods on an engine and remembers the state of the world. The tension,
 * day or night, inside or outside and the weather belong to the world, not to
 * a mood: they stay as they are when the mood changes.
 */
function createPlayer(K, engine, options) {
  const manual = !!options.manual; // true while rendering: nothing runs on a timer
  const world = { tension: null, night: false, inside: false, weather: {} };
  let current = null; // { session, moodId, variation }
  let fading = null; // the session that is fading out after a change of mood
  let wanted = null; // { mood, variation, fade, linger, since }: the latest wish of the game
  let changeEnds = 0; // the sound time at which the latest change of mood has arrived

  const weatherLayers = (mood) => mood.layers.filter((layer) => layer.part === 'weather');
  /** The switchable sounds that start switched off: quiet extras, and weather that is not there. */
  const offIds = (mood) =>
    mood.layers
      .filter((layer) => layer.toggle && (layer.part === 'weather' ? !(world.weather[layer.id] > 0) : layer.defaultOff))
      .map((layer) => layer.id);

  /**
   * Remember the mood the game wants. The music turns to it in attend().
   *
   * A player who walks fast crosses many landscapes in a few seconds. If
   * every one of them started its mood at once, each would be cut off while
   * it had barely faded in, and the music would sink away. So the wish is
   * only written down here.
   */
  function play(command) {
    const mood = K.moods[command.mood];
    if (!mood) throw new Error(`unknown mood "${command.mood}"`);
    const variation = command.variation || 1;
    const sameWish = wanted && wanted.mood === mood && wanted.variation === variation;
    wanted = {
      mood,
      variation,
      fade: command.fade == null ? CROSSFADE_SECONDS : command.fade,
      linger: command.linger == null ? LINGER_SECONDS : command.linger,
      since: sameWish ? wanted.since : engine.ctx.currentTime,
    };
    attend();
  }

  /**
   * Turn to the wanted mood as soon as the music is ready for it.
   *
   * Two rules keep the music whole. One change at a time: a mood that is
   * fading in is first allowed to arrive. And a wish must last a moment: a
   * landscape the player only brushes past does not change the music.
   */
  function attend() {
    if (!wanted) return;
    const now = engine.ctx.currentTime;
    const playing = current && !current.session.stopping && !current.session.stopped;
    if (playing) {
      if (current.moodId === wanted.mood.id && current.variation === wanted.variation) {
        wanted = null; // the player came back: what plays is what is wanted
        return;
      }
      if (now < changeEnds) return;
      if (now - wanted.since < wanted.linger) return;
    }
    const wish = wanted;
    wanted = null;
    change(wish.mood, wish.variation, wish.fade);
  }

  function change(mood, variation, fade) {
    let carry;
    if (current && !current.session.stopped) {
      // Never more than two at once: one still fading from an earlier change goes now.
      if (fading && !fading.stopped) fading.stop(0.15);
      fading = current.session;
      fading.stop(fade, true);
      // The weather that is playing goes on without building up again.
      carry = weatherLayers(mood).filter((layer) => world.weather[layer.id] > 0).map((layer) => layer.id);
    }
    const session = engine.start(mood, {
      manual,
      fadeIn: fade,
      crossfade: !!carry,
      carry: carry || [],
      off: offIds(mood),
      variation,
      tension: world.tension,
      inside: world.inside,
      night: world.night,
      amounts: { ...world.weather },
    });
    current = { session, moodId: mood.id, variation };
    changeEnds = engine.ctx.currentTime + fade;
  }

  const live = () => (current && !current.session.stopped ? current.session : null);

  const commands = {
    play,
    tension(command) {
      world.tension = command.level || null;
      if (live()) live().setTension(world.tension);
    },
    night(command) {
      world.night = !!command.on;
      if (live()) live().setNight(world.night);
    },
    inside(command) {
      world.inside = !!command.on;
      if (live()) live().setInside(world.inside);
    },
    weather(command) {
      const amount = Math.max(0, Math.min(1, Number(command.amount) || 0));
      const was = world.weather[command.id] > 0;
      if (amount > 0) world.weather[command.id] = amount;
      else delete world.weather[command.id];
      const session = live();
      if (!session || !session.mood.layers.some((layer) => layer.id === command.id)) return;
      if (amount > 0) session.setAmount(command.id, amount);
      if (was !== amount > 0) session.setLayerOn(command.id, amount > 0);
    },
    trigger(command) {
      if (live()) live().trigger(command.id);
    },
    volume(command) {
      const value = Math.max(0, Math.min(1, Number(command.value)));
      engine.master.gain.setTargetAtTime(value, engine.ctx.currentTime, 0.2);
    },
    stop(command) {
      engine.stopAll(command.fade == null ? 3 : command.fade);
      current = null;
      wanted = null;
    },
  };

  return {
    world,
    /** Carry out one command. Unknown commands are an error, never a crash. */
    run(command) {
      const action = commands[command.do];
      if (!action) throw new Error(`unknown command "${command.do}"`);
      action(command);
    },
    attend,
    /** Let every session plan its next sounds (only needed while rendering). */
    tick() {
      attend();
      for (const session of engine.sessions) session.tick();
    },
    state() {
      const session = live();
      return {
        mood: current ? current.moodId : null,
        wanted: wanted ? wanted.mood.id : null,
        variation: current ? current.variation : null,
        tension: world.tension,
        night: world.night,
        inside: world.inside,
        weather: { ...world.weather },
        sessions: engine.sessions.length,
        voiced: session ? session.voiced : [],
        time: engine.ctx.currentTime,
      };
    },
  };
}

/** What the game may want to know about each mood. */
function describeMoods(K) {
  return Object.values(K.moods).map((mood) => ({
    id: mood.id,
    name: mood.name,
    place: K.placeOf(mood),
    night: !!mood.night,
    inside: !!mood.inside,
    weather: mood.layers.filter((layer) => layer.part === 'weather').map((layer) => layer.id),
  }));
}

// ----- Playing live -----

function say(message) {
  process.stdout.write(JSON.stringify(message) + '\n');
}

function playLive(K, version, silent) {
  let ctx;
  let device = !silent;
  if (device) {
    try {
      // "playback": a larger buffer, so a busy moment does not make the sound crackle.
      ctx = new AudioContext({ latencyHint: 'playback' });
    } catch (error) {
      say({ event: 'error', message: `no sound device: ${error.message}` });
      device = false;
    }
  }
  // Without a sound device the engine still runs, into nothing. The game goes on.
  if (!ctx) ctx = new AudioContext({ sinkId: { type: 'none' } });

  const engine = K.createEngine({ context: ctx });
  const player = createPlayer(K, engine, { manual: false });
  say({ event: 'ready', version, device, sampleRate: ctx.sampleRate, moods: describeMoods(K) });

  // A wish for another mood may have to wait a moment; keep looking whether it is time.
  setInterval(() => {
    try {
      player.attend();
    } catch (error) {
      say({ event: 'error', message: error.message });
    }
  }, ATTEND_SECONDS * 1000);

  const quit = () => {
    ctx.close().finally(() => process.exit(0));
    setTimeout(() => process.exit(0), 500); // do not hang on a device that will not close
  };
  const lines = readline.createInterface({ input: process.stdin });
  lines.on('line', (line) => {
    if (!line.trim()) return;
    try {
      const command = JSON.parse(line);
      if (command.do === 'quit') return quit();
      if (command.do === 'state') return say({ event: 'state', ...player.state() });
      player.run(command);
    } catch (error) {
      say({ event: 'error', message: error.message });
    }
  });
  // The game is gone (it quit or crashed): never keep playing on our own.
  lines.on('close', quit);
}

// ----- Rendering a script to a file -----

async function render(folder, scriptPath, outPath) {
  const script = JSON.parse(fs.readFileSync(scriptPath, 'utf8'));
  const timers = soundClock();
  const { K } = loadKlankwerk(folder, timers.clock);
  const seconds = script.seconds;
  const ctx = new OfflineAudioContext(2, Math.ceil(RENDER_RATE * seconds), RENDER_RATE);
  const engine = K.createEngine({ context: ctx });
  const player = createPlayer(K, engine, { manual: true });
  const todo = [...script.commands].sort((a, b) => a.at - b.at);
  const runDue = (time) => {
    while (todo.length && todo[0].at <= time + 1e-6) player.run(todo.shift());
  };
  runDue(0);
  // Stop the clock every fifth of a second, as the timer of a live engine would.
  const ticks = Math.floor(seconds / RENDER_TICK_SECONDS);
  for (let tick = 1; tick < ticks; tick++) {
    const time = tick * RENDER_TICK_SECONDS;
    ctx.suspend(time).then(() => {
      timers.advance(time);
      runDue(time);
      player.tick();
      ctx.resume();
    });
  }
  const started = Date.now();
  const sound = await ctx.startRendering();
  writeWav(outPath, sound);
  const left = sound.getChannelData(0);
  let peak = 0;
  let squares = 0;
  for (let i = 0; i < left.length; i++) {
    peak = Math.max(peak, Math.abs(left[i]));
    squares += left[i] * left[i];
  }
  say({
    event: 'rendered',
    file: outPath,
    seconds,
    tookSeconds: (Date.now() - started) / 1000,
    peak: Number(peak.toFixed(4)),
    loudness: Number(Math.sqrt(squares / left.length).toFixed(4)),
  });
}

/** Write stereo sound as a 16-bit WAV file. */
function writeWav(outPath, sound) {
  const left = sound.getChannelData(0);
  const right = sound.getChannelData(1);
  const bytes = left.length * 4;
  const data = Buffer.alloc(44 + bytes);
  data.write('RIFF', 0);
  data.writeUInt32LE(36 + bytes, 4);
  data.write('WAVEfmt ', 8);
  data.writeUInt32LE(16, 16);
  data.writeUInt16LE(1, 20); // plain samples
  data.writeUInt16LE(2, 22); // two channels
  data.writeUInt32LE(sound.sampleRate, 24);
  data.writeUInt32LE(sound.sampleRate * 4, 28);
  data.writeUInt16LE(4, 32);
  data.writeUInt16LE(16, 34);
  data.write('data', 36);
  data.writeUInt32LE(bytes, 40);
  const whole = (value) => Math.max(-32768, Math.min(32767, Math.round(value * 32767)));
  for (let i = 0; i < left.length; i++) {
    data.writeInt16LE(whole(left[i]), 44 + i * 4);
    data.writeInt16LE(whole(right[i]), 46 + i * 4);
  }
  fs.writeFileSync(outPath, data);
}

// ----- Start -----

const args = process.argv.slice(2);
const folder = args[0];
if (!folder) {
  process.stderr.write('usage: node host.mjs <klankwerk folder> [--silent] [--render <script.json> <out.wav>] [--seed <number>]\n');
  process.exit(2);
}
const seedAt = args.indexOf('--seed');
if (seedAt >= 0) seedRandom(Number(args[seedAt + 1]));

try {
  const renderAt = args.indexOf('--render');
  if (renderAt >= 0) {
    await render(folder, args[renderAt + 1], args[renderAt + 2]);
    process.exit(0);
  } else {
    const { K, version } = loadKlankwerk(folder, REAL_CLOCK);
    playLive(K, version, args.includes('--silent'));
  }
} catch (error) {
  say({ event: 'error', message: `the sound host stopped: ${error.message}` });
  process.exit(1);
}
