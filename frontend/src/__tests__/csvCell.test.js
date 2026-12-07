import { describe, it, expect } from "vitest";
import { csvCell, csvRows } from "../utils/csv";

describe("csvCell", () => {
  it("neutralises formula cells and keeps plain numbers", () => {
    expect(csvCell("=HYPERLINK(1)")).toBe("'=HYPERLINK(1)");
    expect(csvCell("@SUM(A1)")).toBe("'@SUM(A1)");
    expect(csvCell("-12.50")).toBe("-12.50");
    expect(csvCell(null)).toBe("");
    expect(csvRows([["a,b", 'say "hi"']])).toBe('"a,b","say ""hi"""');
  });
});
