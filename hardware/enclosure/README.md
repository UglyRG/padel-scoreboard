# Padel scoreboard enclosure v2

The builder printed this enclosure on a Bambu Lab A1 and confirmed that the display, Raspberry Pi Zero 2 W and power bank fit together. The 64 × 32 LED matrix sits behind the front bezel. The Pi mounts on a shelf that slides in above the Xiaomi PB2030MI power bank.

<a href="scoreboard.jpg"><img src="scoreboard.jpg" width="420" alt="Assembled red enclosure with the LED matrix mounted and two black Bluetooth clickers in front"></a>

## Export and arrange the four parts

Open [the v2 OpenSCAD source](padel_scoreboard_enclosure_v2.scad). It opens in the `"exploded"` view. Use `PART = "assembly";` to see how everything fits. For printing, set `PART` to each value below in turn, render with **F6** and export each part as a separate STL.

Use **two build plates** in Bambu Studio. Put the shell alone on the first plate, with its **179 mm side parallel to the bed’s front-to-back travel** (Y axis). The other three parts share the second plate.

| Build plate | Part | OpenSCAD `PART` | Orientation |
| --- | --- | --- | --- |
| 1 | Shell | `"shell"` | Front face on the bed |
| 2 | Display retaining plate | `"plate"` | Pads up |
| 2 | Pi shelf | `"shelf"` | Standoffs up |
| 2 | Back cover | `"back"` | Outside face on the bed |

## Bambu Lab A1 print settings

These are the settings used for this build.

| Setting | Value |
| --- | --- |
| Profile | 0.20 mm Standard |
| Wall loops | 3 |
| Infill | 15–20% gyroid |
| Supports | Off |
| Brim type | Outer and inner brim |
| Brim width | 10 mm |
| Printing speed | Silent (50%) |
| Bed temperature | 80 °C |

## Assembly hardware

| Quantity | Item | Placement |
| --- | --- | --- |
| 8 | M3 × 8–10 mm screws | 4 for the retaining plate and 4 for the back cover |
| 4 | M2.5 × 6 mm screws | Raspberry Pi to shelf |
| As needed | Foam tape | Retaining plate pads and back cover ribs |
