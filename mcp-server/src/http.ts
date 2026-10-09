import { createMcpExpressApp } from "@modelcontextprotocol/sdk/server/express.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import type { Express } from "express";
import { creerServeur, type Dependances } from "./server.js";

export function creerAppHttp(deps: Dependances): Express {
  const app = createMcpExpressApp({
    host: "0.0.0.0",
    allowedHosts: ["localhost", "127.0.0.1", "mcp-server"],
  });

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  app.post("/mcp", async (req, res) => {
    const serveur = creerServeur(deps);
    const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
    res.on("close", () => {
      void transport.close();
      void serveur.close();
    });
    await serveur.connect(transport);
    await transport.handleRequest(req, res, req.body);
  });

  return app;
}
