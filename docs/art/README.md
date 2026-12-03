# The header drawing

`header.js` draws `docs/img/header.png` with [Rough.js](https://roughjs.com) (sketchy strokes) and
[resvg](https://github.com/RazrFalcon/resvg) (to rasterise), lettered in the Caveat font (SIL Open Font License,
not included here):

```bash
npm install roughjs @resvg/resvg-js
curl -fsSL -o Caveat.ttf "https://raw.githubusercontent.com/google/fonts/main/ofl/caveat/Caveat%5Bwght%5D.ttf"
node header.js ../img/header.png
```
