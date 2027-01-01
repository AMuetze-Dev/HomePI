import { expect, it } from "vitest";

import { schreibeBedingung } from "./bedingung";

it.each([
  ["(width >= 48rem)", "(min-width: 48rem)"],
  ["(width < 48rem)", "(max-width: 47.99rem)"],
  ["(height <= 500px)", "(max-height: 500px)"],
  ["(40rem <= width < 60rem)", "(min-width: 40rem) and (max-width: 59.99rem)"],
  ["(prefers-reduced-motion: reduce)", "(prefers-reduced-motion: reduce)"],
])("%s wird %s", (neu, alt) => {
  expect(schreibeBedingung(neu)).toBe(alt);
});
