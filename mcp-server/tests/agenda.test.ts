import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { Agenda, ecrireAgenda, genererCreneaux, lundiDeLaSemaine } from "../src/agenda.js";

describe("lundiDeLaSemaine", () => {
  it("ramène un mardi et un dimanche au lundi précédent", () => {
    expect(lundiDeLaSemaine(new Date(2025, 11, 9))).toBe("2025-12-08");
    expect(lundiDeLaSemaine(new Date(2025, 11, 14))).toBe("2025-12-08");
  });
});

describe("genererCreneaux", () => {
  const creneaux = genererCreneaux("2025-12-08");

  it("est déterministe", () => {
    expect(genererCreneaux("2025-12-08")).toEqual(creneaux);
  });

  it("produit 4 créneaux par jour ouvré, sans week-end ni jour férié", () => {
    expect(creneaux).toHaveLength(18 * 4);
    for (const c of creneaux) {
      expect([0, 6]).not.toContain(new Date(c.debut.slice(0, 10)).getUTCDay());
      expect(c.debut.startsWith("2025-12-25")).toBe(false);
    }
    expect(creneaux.some((c) => c.client === null)).toBe(true);
    expect(creneaux.some((c) => c.client !== null)).toBe(true);
  });
});

describe("Agenda", () => {
  const chemin = join(mkdtempSync(join(tmpdir(), "agenda-")), "agenda.sqlite");
  ecrireAgenda(chemin, genererCreneaux("2025-12-08"));
  const agenda = new Agenda(chemin);

  it("liste les créneaux libres entre deux dates incluses", () => {
    const libres = agenda.creneauxLibres("2025-12-08", "2025-12-09");
    expect(libres.length).toBeGreaterThan(0);
    expect(libres.every((c) => c.client === null && c.debut < "2025-12-10")).toBe(true);
  });

  it("réserve un créneau libre une seule fois", () => {
    const [libre] = agenda.creneauxLibres("2025-12-08", "2025-12-12");
    expect(agenda.reserverCreneau(libre.id, "Mme Leroy").client).toBe("Mme Leroy");
    expect(() => agenda.reserverCreneau(libre.id, "M. Autre")).toThrow("déjà réservé");
  });
});
