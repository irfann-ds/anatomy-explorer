# Anatomy Explorer

A 3D human body you can spin around, take apart and read about, right in your browser.

**[Open the live site →](https://irfann-ds.github.io/anatomy-explorer/)**

[![The liver highlighted in the 3D body, with its explanation beside it](preview.jpg)](https://irfann-ds.github.io/anatomy-explorer/)

I came across [ZygoteBody](https://www.zygotebody.com) and wondered if I could make something like it myself. It started as just a skeleton. Then came the organs, then the muscles, then the vessels and nerves, and now there are 1,159 parts you can click on.

## What you can do

- **Look around.** Drag to turn the body and scroll to zoom.
- **Click anything.** Each part tells you what it is and what it does, in plain language. Most also have something good to know, like which wrist bone breaks most often.
- **Pick a system.** Heart and vessels, brain and nerves, digestion and six more.
- **See through it.** Fade the muscles to find the bones and organs underneath.
- **Search.** Type "biceps" or "aorta" and go straight there.
- **Check the facts.** Every part lists the sources behind its text.

It works on phones too.

## Run it yourself

There's nothing to install or build. You just need Python to serve the files:

```bash
git clone https://github.com/irfann-ds/anatomy-explorer.git
cd anatomy-explorer
python3 -m http.server 8000
```

Then open http://localhost:8000. Double-clicking `index.html` won't work, because browsers block 3D files loaded that way.

## How it's made

It's plain HTML, CSS and JavaScript, with [Three.js](https://threejs.org) doing the 3D. No framework, no build step.

| File | What's in it |
| --- | --- |
| `app.js` | The 3D view, search and navigation |
| `content.json` | All the explanations and their sources |
| `models/` | The 3D models and their part names |
| `tools/` | The Python scripts that prepared the organs, muscles, vessels and nerves |

Two things took some work:

- **Making it load quickly.** All five models together come to about 5.5 MB. The scripts simplify the shapes and compress what's left.
- **Making the vessels fit.** Most of the blood vessels and all the nerves come from a different version of the body, with different proportions. I had to line up the parts both versions share and move the rest to match.

I built it with help from [Claude Code](https://claude.com/claude-code), which is why GitHub may show Claude in the contributors list.

## Good to know before you rely on it

- The body is male only, and a few things are missing, such as the spinal cord, the thyroid and the mouth.
- Vessels and nerves in the limbs and head are close, but not exact. They can be a few millimeters off, and more in places.
- It's for learning and curiosity, not medical advice.

Spotted a mistake? Please [open an issue](https://github.com/irfann-ds/anatomy-explorer/issues). Corrections are very welcome.

## Thanks and credits

This wouldn't exist without people who share their work openly:

- **3D models:** [BodyParts3D](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html), © The Database Center for Life Science. The muscles, vessels and nerves are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The bones and organs, including the picture above, are under [CC BY-SA 2.1 Japan](https://creativecommons.org/licenses/by-sa/2.1/jp/deed.en). I modified all of them.
- **Skeleton:** simplified by [OrganUI](https://github.com/organui/skeleton-3d).
- **Facts:** mainly [OpenStax Anatomy and Physiology 2e](https://openstax.org/details/books/anatomy-and-physiology-2e), StatPearls and the US National Institutes of Health.

If you reuse the models, please keep these credits. The full details are in [models/ATTRIBUTION.md](models/ATTRIBUTION.md).

## License

The code is under the [MIT License](LICENSE), so feel free to use it in your own projects. That covers the code only, not the explanations in `content.json`. The 3D models and the picture above keep the licenses listed under credits, and Three.js and meshoptimizer keep their own MIT licenses.
