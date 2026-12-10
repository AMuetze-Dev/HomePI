import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as api from "./api";
import { PdfBlatt } from "./PdfBlatt";

const gezeichnet = vi.fn(() => ({ cancel: vi.fn(), promise: Promise.resolve() }));

vi.mock("pdfjs-dist", () => ({
  GlobalWorkerOptions: {},
  getDocument: () => ({
    promise: Promise.resolve({
      numPages: 2,
      getPage: () =>
        Promise.resolve({
          getViewport: () => ({ width: 100, height: 140 }),
          render: gezeichnet,
        }),
    }),
    destroy: () => Promise.resolve(),
  }),
}));
vi.mock("pdfjs-dist/build/pdf.worker.min.mjs?url", () => ({ default: "worker.js" }));

beforeEach(() => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as never);
});
afterEach(() => vi.restoreAllMocks());

describe("PdfBlatt", () => {
  it("zeichnet jede Seite", async () => {
    vi.spyOn(api, "ladeZettel").mockResolvedValue(new ArrayBuffer(4));
    render(<PdfBlatt url="/x" />);
    expect(screen.getByRole("status", { name: "PDF wird geladen" })).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: /Seite 2 von 2/ })).toBeInTheDocument();
    await vi.waitFor(() => expect(gezeichnet).toHaveBeenCalledTimes(2));
  });

  it("sagt, wenn es nicht geht", async () => {
    vi.spyOn(api, "ladeZettel").mockRejectedValue(new Error("Weg"));
    render(<PdfBlatt url="/x" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Weg");
  });
});
