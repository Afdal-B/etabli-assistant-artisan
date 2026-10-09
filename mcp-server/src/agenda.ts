import { rmSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

export interface Creneau {
  id: number;
  debut: string;
  fin: string;
  client: string | null;
}

export class Agenda {
  private readonly db: DatabaseSync;

  constructor(chemin: string) {
    this.db = new DatabaseSync(chemin);
  }

  creneauxLibres(du: string, au: string): Creneau[] {
    return this.db
      .prepare(
        "SELECT * FROM creneaux WHERE client IS NULL AND debut >= ? AND debut <= ? ORDER BY debut",
      )
      .all(du, `${au}T23:59`) as unknown as Creneau[];
  }

  reserverCreneau(id: number, client: string): Creneau {
    const { changes } = this.db
      .prepare("UPDATE creneaux SET client = ? WHERE id = ? AND client IS NULL")
      .run(client, id);
    if (changes === 0) throw new Error(`Le créneau ${id} n'existe pas ou est déjà réservé.`);
    return this.db.prepare("SELECT * FROM creneaux WHERE id = ?").get(id) as unknown as Creneau;
  }
}

const HEURES = [
  ["08:00", "10:00"],
  ["10:00", "12:00"],
  ["14:00", "16:00"],
  ["16:00", "18:00"],
];

const FERIES = ["01-01", "05-01", "05-08", "07-14", "08-15", "11-01", "11-11", "12-25"];

const TAUX_RESERVE = 0.55;

function aleatoire(graine: number): () => number {
  let a = graine;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function lundiDeLaSemaine(date: Date): string {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}

export function genererCreneaux(debut: string, semaines = 4): Creneau[] {
  const tirage = aleatoire(42);
  const creneaux: Creneau[] = [];
  const jour = new Date(`${debut}T00:00:00Z`);
  for (let i = 0; i < semaines * 7; i++) {
    const date = jour.toISOString().slice(0, 10);
    const ouvre = jour.getUTCDay() >= 1 && jour.getUTCDay() <= 5 && !FERIES.includes(date.slice(5));
    if (ouvre) {
      for (const [h1, h2] of HEURES) {
        creneaux.push({
          id: creneaux.length + 1,
          debut: `${date}T${h1}`,
          fin: `${date}T${h2}`,
          client: tirage() < TAUX_RESERVE ? "Déjà réservé" : null,
        });
      }
    }
    jour.setUTCDate(jour.getUTCDate() + 1);
  }
  return creneaux;
}

export function ecrireAgenda(chemin: string, creneaux: Creneau[]): void {
  rmSync(chemin, { force: true });
  const db = new DatabaseSync(chemin);
  db.exec("CREATE TABLE creneaux (id INTEGER PRIMARY KEY, debut TEXT, fin TEXT, client TEXT)");
  const insertion = db.prepare("INSERT INTO creneaux VALUES (?, ?, ?, ?)");
  for (const c of creneaux) insertion.run(c.id, c.debut, c.fin, c.client);
  db.close();
}
