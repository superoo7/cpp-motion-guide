# C++ Motion Guide

Block out a short film with 3D shapes, camera moves and cuts. This fork runs the same `film.cpp` on macOS, Linux and Windows. It renders a silent 1920 × 1080 H.264 MP4 locally. You don't need a browser, Blender, an account or video credits.

[Original video](https://youtu.be/ezoixH2YtUQ) · [Five-step walkthrough](WORKFLOW.md) · [WHITEOUT prompts](WHITEOUT.md) · [Original Windows benchmark](BENCHMARK.md)

## 1. Get the tools

Start in the folder containing `guide.py` in **this fork**. The original Windows starter ZIP lacks the macOS and Linux renderer. All platforms need Python 3.9 or newer, FFmpeg with `libx264` and FFprobe on your PATH. There are no pip dependencies.

### macOS

Install the Xcode Command Line Tools if `c++ --version` fails. You can install [FFmpeg through Homebrew](https://formulae.brew.sh/formula/ffmpeg).

```sh
xcode-select --install
brew install ffmpeg
```

Run from a Terminal session with access to the Mac's GPU. The renderer uses the system OpenGL 4.1 framework through CGL. [Apple has deprecated OpenGL](https://developer.apple.com/library/archive/documentation/GraphicsImaging/Conceptual/OpenGL-MacProgGuide/opengl_intro/opengl_intro.html).

### Linux, including SSH

Install a C++17 compiler, the OpenGL and EGL development files, and a driver that supports desktop OpenGL 3.3. On Ubuntu or Debian, run these commands.

```sh
sudo apt update
sudo apt install g++ python3 ffmpeg libegl-dev libgl-dev
```

The renderer uses [EGL devices](https://registry.khronos.org/EGL/extensions/EXT/EGL_EXT_platform_device.txt) offscreen. You can render over SSH without X forwarding, a desktop or a monitor. The terminal and the JSON file show which adapter rendered the frames.

<details>
<summary>Ubuntu or Debian without sudo</summary>

If the compiler, FFmpeg, drivers, `libGL.so.1` and `libEGL.so.1` are already installed, you can keep the missing headers in the checkout. Run this from the repository root.

```sh
mkdir -p .build/linux
(
  cd .build/linux || exit 1
  apt-get download libgl-dev libegl-dev
  for package in libgl-dev_*.deb libegl-dev_*.deb; do
    dpkg-deb -x "$package" .
  done
)
```

The compiler and `doctor.py` look in `.build/linux/usr/include`. Repeat this step if you remove `.build`.

</details>

### Windows x64

Use a hardware Direct3D 11 adapter with feature level 11.0 or higher. Install [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with **Desktop development with C++**, MSVC for x64 and a Windows SDK. Install [Python](https://www.python.org/downloads/windows/) and a [Windows FFmpeg build](https://ffmpeg.org/download.html#build-windows) with `libx264`.

## 2. Play your first four seconds

On macOS and Linux, run these commands in the checkout.

```sh
python3 doctor.py
python3 guide.py starter
```

On Windows, double-click **Run Starter.cmd** or replace `python3` with `py -3` or `python` in the examples. The setup check and renderer run locally. Neither installs software nor uploads anything.

Open `renders/starter/starter-guide.mp4`. Look for an orange ball in a wide shot. At two seconds the camera cuts to a close tracking shot. The movie has 96 frames at 24 fps.

The first run compiles the renderer and the film. Run the render command again to see `Reusing engine` and `Reusing film`. Each MP4 has a JSON file with the cut list, frame count, adapter, export time and checksums.

Keep `.build` local to each machine. On macOS and Linux, set `CXX` to a C++17 compiler if you want to override `c++`. The cache separates builds by platform, architecture and compiler path. Editing a film reuses the renderer.

## 3. Direct a scene

**With a coding assistant** open this folder as a local workspace, paste [PROMPT.txt](PROMPT.txt) and add your shot list. The assistant needs permission to edit the folder and run local commands. Review generated C++ before running it. Use the [five-step walkthrough](WORKFLOW.md) if you need a shot list, image prompts or a video prompt.

**By hand** create a copy, then change the first lens in `films/my-film/film.cpp` from `34` to `50`. The ball should appear larger from the same camera position. Keep the original starter intact.

```sh
python3 guide.py --new my-film
```

After saving the edit, run the following commands. The first prints the cuts, the second previews shot one, and the third exports the whole film.

```sh
python3 guide.py my-film --info
python3 guide.py my-film --shot 1
python3 guide.py my-film
```

Open `renders/my-film/my-film-guide.mp4`. The default output is replaced on the next render. Use a fresh path with `--out` to keep a version.

### Render a scene over SSH

Use the same fork on both machines. For a checkout at `~/Project/cpp-motion-guide` on the Linux host, replace `render-host` with your SSH alias. Run these commands from your local checkout. The first command copies your film over the remote copy.

```sh
rsync -a films/my-film render-host:Project/cpp-motion-guide/films/
ssh render-host 'cd ~/Project/cpp-motion-guide && python3 guide.py my-film'
mkdir -p renders/remote
scp 'render-host:Project/cpp-motion-guide/renders/my-film/my-film-guide.*' renders/remote/
```

## What the fork includes

- The C++ renderer, shader, Python build helper, setup check, a two-shot bouncing ball scene, prompts and documentation. [MIT license](LICENSE).
- The benchmark describes the original Windows renderer. Its timings do not cover these macOS and Linux builds. The finished WHITEOUT scene, character art, paid video generations and account data stay outside the starter.
- The MP4 sets rough camera positions, framing, scale, shot length and movement. A person or coding assistant still stages the shots. The guide has no sound. A separate video model can add the final appearance, performance and sound. It can also change details or miss a cut.
- The measured speed and cost comparisons covered **one new scene and one edit with tools already installed**. Setup, renderer development, image generation and the finished film have separate costs. [Read the test and its limits](BENCHMARK.md).

## Work on one shot at a time

```sh
python3 guide.py my-film --shot 2 --out renders/take-02.mp4
python3 guide.py my-film --start 0 --frames 24
python3 guide.py my-film --pass clean
python3 guide.py my-film --pass wire
python3 guide.py my-film --pass depth
python3 guide.py my-film --pass ids
```

Shots start at 1 on the command line. Frame numbers start at 0. The clean pass only hides subjects when your scene checks `s.empty`. The sample uses `libx264`. On a machine with a compatible NVIDIA driver and FFmpeg build, add `--nv` to use the NVIDIA H.264 encoder. This flag only changes video encoding.

| Inside [film.cpp](films/starter/film.cpp) | Meaning |
| --- | --- |
| `t.frame`, `t.seconds` | Frame and time in the film |
| `t.shot`, `t.local`, `t.time` | Zero-based shot, frame and time since the cut |
| `t.u` | Progress from 0 to 1 in a multi-frame shot |
| `s.camera` | Position, target, focal length in mm on a 36 mm gate, optional roll in radians |
| `s.box`, `s.tube`, `s.ball` | Shapes in metres with Y up |
| `s.group` | Object group for the ID pass |

See [scene.hpp](engine/scene.hpp) for shapes and [film.hpp](engine/film.hpp) for timing. The renderer works on several frames at once. Calculate poses from the current time so the result works in any processing order.

## If something goes wrong

- Run `python3 doctor.py` to check prerequisites. Run `python3 guide.py starter --info` to check the build and shot list without opening a graphics context.
- If CGL fails on macOS, run the render from Terminal in a logged-in desktop session. A sandbox can block access to the GPU.
- If EGL fails on Linux, check access to the GPU and its EGL driver. With Mesa installed, try [software rendering](https://docs.mesa3d.org/envvars.html) with `LIBGL_ALWAYS_SOFTWARE=1 python3 guide.py starter`. Look for `llvmpipe` in the adapter name.
- If MSVC fails on Windows, try an **x64 Native Tools Command Prompt** and check your Visual Studio workload.
- If FFmpeg fails, confirm that `ffmpeg` and `ffprobe` run in the same shell. Try the default encoder without `--nv`.
- If only your film fails, run `python3 guide.py --list` and check the shot list with `--info`. Use whole positive frame counts. Keep the camera and its target apart and avoid looking straight up or down.

Run `python3 tests/test_render.py` to decode the starter across the camera cut and check all five passes. The test writes temporary files and leaves your renders intact.

[Watch the original Rise walkthrough](https://www.youtube.com/watch?v=a23gfI0mVqw) for the earlier Three.js version of this workflow.
