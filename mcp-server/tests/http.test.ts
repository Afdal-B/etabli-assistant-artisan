import { request, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { creerAppHttp } from "../src/http.js";
import { dependancesDeTest } from "./helpers.js";

let serveurHttp: Server;
let base: string;

beforeAll(async () => {
  serveurHttp = creerAppHttp(dependancesDeTest()).listen(0);
  await new Promise((ok) => serveurHttp.once("listening", ok));
  base = `http://localhost:${(serveurHttp.address() as AddressInfo).port}`;
});

afterAll(() => {
  serveurHttp.close();
});

describe("transport HTTP", () => {
  it("répond sur /health", async () => {
    const r = await fetch(`${base}/health`);
    expect(await r.json()).toEqual({ status: "ok" });
  });

  it("sert les outils MCP sur /mcp", async () => {
    const client = new Client({ name: "test-http", version: "0.0.0" });
    await client.connect(new StreamableHTTPClientTransport(new URL(`${base}/mcp`)));
    const { tools } = await client.listTools();
    expect(tools).toHaveLength(5);
    await client.close();
  });

  it("refuse un en-tête Host non autorisé (DNS rebinding)", async () => {
    const port = (serveurHttp.address() as AddressInfo).port;
    const statut = await new Promise<number | undefined>((ok, ko) => {
      const req = request(
        { port, method: "POST", path: "/mcp", headers: { Host: "attaquant.example" } },
        (res) => ok(res.statusCode),
      );
      req.on("error", ko);
      req.end("{}");
    });
    expect(statut).toBe(403);
  });
});
