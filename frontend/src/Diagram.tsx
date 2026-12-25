import type { CSSProperties } from "react";

const colors = {
  played: "#c27613",
  attack: "#bf2938",
  control: "#5b40bb",
  support: "#006953",
  focus: "#d06307",
  engine: "#096ec7",
};
type Role = keyof typeof colors;
export type Diagram = {
  caption: string;
  arrows: { start: string; end: string; role: Role }[];
  squares: { square: string; role: Role }[];
};

export function pathDiagram(uci: string, caption: string): Diagram {
  const end = uci.slice(2, 4);
  return {
    caption,
    arrows: [{ start: uci.slice(0, 2), end, role: "engine" }],
    squares: [{ square: end, role: "engine" }],
  };
}

export function overlay(diagram?: Diagram) {
  const styles: Record<string, CSSProperties> = {};
  for (const { square, role } of diagram?.squares ?? []) {
    styles[square] = {
      boxShadow:
        "inset 0 0 0 4px " +
        colors[role] +
        ", inset 0 0 0 100px " +
        colors[role] +
        "35",
    };
  }
  return {
    styles,
    arrows: (diagram?.arrows ?? []).map(({ start, end, role }) => ({
      startSquare: start,
      endSquare: end,
      color: colors[role] + "d9",
    })),
  };
}

export function Caption({ diagram }: { diagram: Diagram }) {
  const role = diagram.arrows[0]?.role ?? diagram.squares[0]?.role ?? "focus";
  return (
    <div
      className="flex gap-2 items-center text-xs leading-5"
      aria-live="polite"
    >
      <span
        aria-hidden
        className="size-2.5 shrink-0 rounded-full"
        style={{ backgroundColor: colors[role] }}
      />
      {diagram.caption}
    </div>
  );
}
