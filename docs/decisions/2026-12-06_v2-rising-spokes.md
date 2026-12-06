# v2: spokes rise to the cylinder's top rim; white PETG at 0.6–3.0 mm

**Status:** accepted for Step 1, 2026-12-06. Replaces [the flat spider](2026-12-06_v2-lithophane-cylinder.md).
Lithophane numbers to be confirmed with the calibration strip.

## Context

The owner rejected the flat spider: spokes must rise at 45° or more so the light reaches the whole cylinder.
They also chose plain white PETG and asked to follow what other people use for lithophane lamps.
Lithophane lamp generators and lamp makers put the bulb near mid-height and use 0.6–0.8 mm for the brightest
parts and 2.8–3.2 mm for the darkest. We found no design with spokes at 45°, so this part is our own idea and
gets extra checks.

## Decision

- **Spokes from the ring to the top rim.** 8 thin blades at 70° from horizontal. This is the only layout that
  keeps the bulb near mid-height, keeps the spokes steep, puts nothing flat in the light, and keeps the joint
  out of the picture.
- **Ring top at 40 mm**, bulb glass at 48–118 mm (mid-height of the 160 mm cylinder).
- **Joint at the top rim:** fins on the spoke ends slide into blind pockets in 8 lugs; the lugs rest on the
  spoke ends. The pockets are open only at the bottom (round 3, owner), so a fin cannot slip out. The cylinder's
  weight holds it on; there is no lock against lifting (owner's choice).
- **Prints:** spider upright with the ring on the bed; cylinder upside down with the lugs on the bed; adapter flat.
- **Filament:** white PETG. Picture 0.6–3.0 mm, plain rims 1.6 mm, strip 0.6–3.2 mm.

## Rejected

- Spokes to the bottom edge (a cone): the bulb sits at the bottom, so the top of the picture gets about 8 % of
  the light. A lithophane can make up about 2× at most.
- Spokes that meet the wall at mid-height: the joint makes a dark band through the middle of the picture.
- Max 1.5 mm for dark areas: thinner than every online source for lamps, so the dark parts would look grey.

## Consequences

- The spider is tall (122 mm) and thin. A test print shows if it wobbles while printing.
- 8 thin shadow lines run up the wall, one per spoke. The picture can ignore them or use them.
- A hand reaches the bulb and nut through the open top, between the spokes.
