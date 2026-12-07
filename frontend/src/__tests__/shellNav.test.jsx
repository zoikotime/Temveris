/**
 * The shared Temveris sidebar: every page sits under its section heading,
 * the current page is marked, picking a page reports it, and the account
 * card opens the account menu.
 */
import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import ShellNav from "../components/shell/ShellNav";

const sections = [
  { key: "A", label: "Home", items: [{ k: "today", label: "Today", icon: "home" }] },
  { key: "B", label: "Pay", items: [
    { k: "estimate", label: "Estimate", icon: "dollar" },
    { k: "payslips", label: "Payslips", icon: "dollar" },
  ] },
];

describe("ShellNav", () => {
  it("marks the current page, reports a pick and opens the account menu", () => {
    const onSelect = vi.fn();
    const signOut = vi.fn();
    render(
      <ShellNav sections={sections} activeKey="payslips" onSelect={onSelect}
        renderIcon={() => null} title="Demo" user={{ name: "Ada Lee", email: "ada@x.test" }}
        menuItems={[{ k: "out", label: "Sign Out", icon: "log_out", danger: true, onClick: signOut }]} />,
    );
    expect(screen.getByText("Pay")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Payslips" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("button", { name: "Estimate" })).not.toHaveAttribute("aria-current");

    fireEvent.click(screen.getByRole("button", { name: "Estimate" }));
    expect(onSelect).toHaveBeenCalledWith(sections[1].items[0]);

    fireEvent.click(screen.getByRole("button", { name: "Account menu" }));
    fireEvent.click(screen.getByRole("menuitem", { name: "Sign Out" }));
    expect(signOut).toHaveBeenCalledTimes(1);
  });
});
