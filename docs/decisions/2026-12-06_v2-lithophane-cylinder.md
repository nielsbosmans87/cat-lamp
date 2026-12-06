# v2: lithophane cylinder with a separate flat spider

**Status:** accepted for Step 1, 2026-12-06 (lithophane numbers to be confirmed with the calibration strip)

## Context

The printer's feedback on v1: it needed supports, the solid parts were too thick (7–10 perimeters), and the
stepped mesh would print rough. They suggested a lithophane: one wall of changing thickness, nothing that needs
supports. The owner chose a Ø140 × 160 mm cylinder with a picture of two sleeping cats.

## Decision

- **Shape:** an open cylinder, Ø140 × 160 mm. Open top and bottom: hand access to bulb and nut, and a chimney for heat.
- **Separate spider, printed flat:** the ring and spokes are a flat part, so nothing can overhang. It is based on
  the v1 ring (Ø47/Ø28 × 5 mm, 24 spokes), but the spokes are thin vertical blades (1.6 mm) so their shadows are thin.
- **Joint:** a small ledge in the cylinder rests on the spider rim; 3 snap clips hold it. The cylinder prints upside
  down so the ledge needs no supports.
- **Ring height:** ring top 45 mm above the bottom edge (owner). The bulb (53–123 mm) sits near the middle of the
  picture, 37 mm under the top edge.
- **Adapter:** flat washer Ø40/Ø28 × 2 mm. Mount order: shoulder → adapter → ring → nut.
- **Filament:** white PETG-GF (owner), with a thinner range than the usual lithophane range.
- **Lithophane numbers (proposal):** brightest 0.6 mm, darkest about 2.2 mm (usual PLA range is 0.6–3.0/3.2 mm;
  no source exists for PETG-GF, so the thinner range is an inference). Plain structure (rims, ledge area) 1.2 mm,
  so there are no dark bands. Layer height 0.08–0.12 mm, 100 % infill (solid), outer walls 20–30 mm/s, thin-wall
  detection off. The calibration strip (0.4–2.4 mm) decides the final range.

## Consequences

- The spider rim and ledge make one narrow band (about 3 mm) that stays darker. The picture should place it on
  purpose, for example as the ground line under the cats.
- The wall below the spider is lit through the gaps between the spokes; 24 thin shadow lines fall there.
