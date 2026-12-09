# Sound

Pyreheart gets its sound from **Klankwerk**, a soundscape engine that writes
its own music and ambience while it plays. Klankwerk was made for web
browsers. Here it runs unchanged beside the game.

## How it fits together

```
the game (Python)                         the sound host (Node)
-----------------                         ---------------------
rules publish events                      host.mjs
  "the landscape changed"                   gives Klankwerk the sound system
        |                                   it expects from a browser
        v                                         |
sound director                                    v
  picks the mood, night, weather,   one     Klankwerk engine,
  tension                           line    instruments and moods
        |                           per           |
        v                           command       v
soundscape  ------------------------------>  your speakers
```

- `pyreheart/game/events.py`: the rules of the game publish what happens.
- `pyreheart/sound/director.py`: decides what the world should sound like.
  The table of which mood belongs to which biome lives here.
- `pyreheart/sound/soundscape.py`: the wishes the game can have, and a silent
  stand-in.
- `pyreheart/sound/klankwerk.py`: starts the sound host and sends it the wishes.
- `sound/host/host.mjs`: the sound host. It runs the Klankwerk files with
  [node-web-audio-api](https://github.com/ircam-ismm/node-web-audio-api),
  which gives Node the same sound system a browser has.
- `sound/klankwerk/`: the Klankwerk engine, its instruments and its moods.
  This folder is not in the repository; see below.

The game never depends on sound. If Node, the host's packages or Klankwerk
are missing, or the host stops, the game goes on in silence. It does say so
once, in the messages: `No sound: <why>.`

## Setting it up

1. Install [Node.js](https://nodejs.org) 20 or newer.
2. Install the host's packages:

   ```
   cd sound/host
   npm install
   ```

3. Copy Klankwerk in. Klankwerk is a web page (an `index.html` with a `js`
   folder) and is a project of its own. Its code lives in a private
   repository, `NilioDev/Klankwerk`; every change to Klankwerk arrives there.
   Get a copy of that repository, then from the root of this one:

   ```
   python tools/import_klankwerk.py <folder with index.html> --version <label>
   ```

   This copies the engine, the instruments and the moods to `sound/klankwerk/`
   (not the page itself) and writes down the order to load them in. Use the
   short name of Klankwerk's latest commit as the label (`git rev-parse
   --short HEAD` in its folder), so the game can tell which Klankwerk it
   plays. Run it again whenever Klankwerk has changed.

Now `python -m pyreheart --sound` plays sound. Without `--sound` the game is
silent: the sound is built in, but stays off until the music itself is
worked on.

## When there is no sound

`python -m pyreheart --sound-check` (or `./Pyreheart --sound-check` in a
packaged game) tries the sound from start to finish without opening the
window. It tells which parts it found, whether the host found a sound
device, plays a mood for a few seconds and passes on what the sound system
said.

One trap is already taken care of. A packaged game tells every program it
starts to look for libraries in the game's own folder first. The host must
use the sound libraries of the computer it runs on, so the game starts it
with the library search path that was there before the game began
(`host_surroundings` in `pyreheart/sound/klankwerk.py`).

## Talking to the host

The host reads commands from its standard input, one JSON object per line:

| Command | What it does |
| --- | --- |
| `{"do":"play","mood":"dark-forest","variation":1}` | Change to a mood; the old one fades out as the new one fades in. See "Changing mood" below. |
| `{"do":"tension","level":"danger"}` | `calm`, `uneasy`, `danger`, or `null` for the mood's own rise and fall. |
| `{"do":"night","on":true}` | Night or day. It changes slowly, like a sunset. |
| `{"do":"inside","on":true}` | Inside or outside, in moods that have an inside. |
| `{"do":"weather","id":"rain","amount":0.6}` | How strong one kind of weather is; 0 switches it off. |
| `{"do":"trigger","id":"thunder"}` | One sound right now. |
| `{"do":"volume","value":0.8}` | How loud everything is. |
| `{"do":"stop","fade":3}` | Fade everything out. |
| `{"do":"state"}` | Report what plays now. |
| `{"do":"quit"}` | Stop the host. |

The tension, day or night, inside or outside and the weather belong to the
world, not to a mood: they stay when the mood changes. The host answers on
its standard output, also one JSON object per line. It stops by itself when
the game is gone.

## Changing mood

A player who walks fast crosses many landscapes in a few seconds. The host
keeps the music whole with two rules:

- One change at a time. A mood that is fading in is allowed to arrive (5
  seconds) before the next change starts. The host remembers only the latest
  wish, so after the wait the music turns to where the player is now.
- A wish must last a moment (1.5 seconds). A landscape the player only
  brushes past does not change the music, and stepping back to the mood that
  plays cancels the wish.

`play` takes two optional numbers for this: `"fade"` (seconds of fading) and
`"linger"` (seconds the wish must last; 0 for a change that must not wait).
The `state` report names the mood that plays (`mood`) and the one that is
waiting (`wanted`).

## Listening without the game

The host can play a script of timed commands into a sound file, faster than
real time:

```
node sound/host/host.mjs sound/klankwerk --seed 7 --render script.json out.wav
```

```json
{"seconds": 60, "commands": [
  {"at": 0, "do": "play", "mood": "dark-forest"},
  {"at": 20, "do": "weather", "id": "rain", "amount": 0.6},
  {"at": 40, "do": "play", "mood": "rolling-hills"}
]}
```
