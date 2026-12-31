# UI assets

- `bg_maya.png` — background photo for the Voice + Chat screens (blurred
  dark-blue city-night / bokeh look, ideally >= 1920x1080). Drop the file
  here and it is picked up on the next launch; while it is missing the app
  paints a navy gradient fallback instead.
- `maya_avatar.png` — round Maya avatar shown in the QML sidebar profile
  block (256x256 RGBA with transparent corners). While it is missing the
  sidebar falls back to an "M" badge.

Bundled into the PyInstaller build via `mayaai.spec` (`app/ui/assets`).
