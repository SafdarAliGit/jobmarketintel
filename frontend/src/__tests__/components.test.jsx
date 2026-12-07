import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Table, Pagination, Badge } from "@/components/ui/misc";
import { Switch, Select } from "@/components/ui/form";
import { cleanParams, fmt, qs } from "@/lib/utils";

describe("utils", () => {
  it("builds query strings without empty values", () => {
    expect(qs({ a: "x", b: "", c: null, d: false, e: 0 })).toBe("?a=x&e=0");
    expect(cleanParams({ a: undefined })).toEqual({});
  });
  it("formats numbers safely", () => {
    expect(fmt.int(null)).toBe("—");
    expect(fmt.pct(12.345)).toBe("12.3%");
    expect(fmt.bytes(2048)).toBe("2.0 KB");
  });
});

describe("Table", () => {
  it("shows an empty message instead of fake rows", () => {
    render(<Table columns={[{ key: "a", label: "A" }]} rows={[]} empty="No data here" />);
    expect(screen.getByText("No data here")).toBeInTheDocument();
  });
  it("renders rows and handles clicks", () => {
    const onClick = vi.fn();
    render(<Table columns={[{ key: "a", label: "A" }]} rows={[{ id: 1, a: "hello" }]} onRowClick={onClick} />);
    fireEvent.click(screen.getByText("hello"));
    expect(onClick).toHaveBeenCalledWith({ id: 1, a: "hello" });
  });
});

describe("form controls", () => {
  it("switch toggles", () => {
    const onChange = vi.fn();
    render(<Switch checked={false} onChange={onChange} label="Online" />);
    fireEvent.click(screen.getByRole("switch"));
    expect(onChange).toHaveBeenCalledWith(true);
  });
  it("select emits value", () => {
    const onChange = vi.fn();
    render(<Select value="" onChange={onChange} placeholder="Any" options={["a", "b"]} aria-label="s" />);
    fireEvent.change(screen.getByLabelText("s"), { target: { value: "b" } });
    expect(onChange).toHaveBeenCalledWith("b");
  });
  it("pagination disables at bounds", () => {
    render(<Pagination page={1} pageSize={10} total={15} onChange={() => {}} />);
    expect(screen.getByText("Previous")).toBeDisabled();
    expect(screen.getByText("Next")).not.toBeDisabled();
    render(<Badge tone="good">ok</Badge>);
  });
});
