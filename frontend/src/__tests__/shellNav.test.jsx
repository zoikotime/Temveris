/**
 * The shared Temveris shell: the rail marks the section holding the current
 * page, the index marks the page itself, and picking a page reports it.
 */
import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import ShellNav from "../components/shell/ShellNav";

const sections = [
  { key: "A", label: "Home", icon: "home", items: [{ k: "today", label: "Today", icon: "home" }] },
  { key: "B", label: "Pay", icon: "dollar", items: [
    { k: "estimate", label: "Estimate", icon: "dollar" },
    { k: "payslips", label: "Payslips", icon: "dollar" },
  ] },
];

describe("ShellNav", () => {
  it("marks the current page and its section, and reports a pick", () => {
    const onSelect = vi.fn();
    render(
      <ShellNav sections={sections} activeKey="payslips" onSelect={onSelect}
        renderIcon={() => null} title="Demo" user={{ name: "Ada Lee", email: "ada@x.test" }} menuItems={[]} />,
    );
    expect(screen.getByRole("button", { name: "Payslips" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("button", { name: "Jump to Pay" })).toHaveAttribute("data-on", "true");
    expect(screen.getByRole("button", { name: "Jump to Home" })).toHaveAttribute("data-on", "false");
    fireEvent.click(screen.getByRole("button", { name: "Estimate" }));
    expect(onSelect).toHaveBeenCalledWith(sections[1].items[0]);
  });
});
