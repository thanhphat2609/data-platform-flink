// The look of the SQL editor. It uses the design tokens, so it follows the light and the dark theme.
import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { EditorView } from "@codemirror/view";
import { tags as t } from "@lezer/highlight";

const colors = HighlightStyle.define([
  { tag: [t.keyword, t.operatorKeyword, t.modifier], color: "var(--color-primary)", fontWeight: "600" },
  { tag: [t.string, t.special(t.string)], color: "var(--status-success)" },
  { tag: [t.number, t.bool, t.null], color: "var(--color-accent)" },
  { tag: [t.lineComment, t.blockComment], color: "var(--color-muted-foreground)", fontStyle: "italic" },
  { tag: [t.typeName, t.standard(t.name)], color: "var(--color-secondary)" },
]);

const mix = (color: string, share: number) => `color-mix(in srgb, var(${color}) ${share}%, transparent)`;

const parts = EditorView.theme({
  "&": { height: "100%", fontSize: "13px", backgroundColor: "var(--color-card)", color: "var(--color-foreground)" },
  ".cm-scroller": { fontFamily: "var(--font-mono)", lineHeight: "1.55" },
  ".cm-content": { caretColor: "var(--color-primary)" },
  ".cm-gutters": {
    backgroundColor: "var(--color-card)",
    color: "var(--color-muted-foreground)",
    border: "none",
  },
  ".cm-activeLine, .cm-activeLineGutter": { backgroundColor: mix("--color-muted", 60) },
  "&.cm-focused .cm-selectionBackground, .cm-selectionBackground, ::selection": {
    backgroundColor: mix("--color-primary", 25),
  },
  "&.cm-focused": { outline: "none" },
  ".cm-tooltip": {
    backgroundColor: "var(--color-card)",
    color: "var(--color-foreground)",
    border: "1px solid var(--color-border)",
    borderRadius: "6px",
  },
  ".cm-tooltip-autocomplete ul li[aria-selected]": {
    backgroundColor: mix("--color-primary", 18),
    color: "var(--color-foreground)",
  },
});

export const editorTheme = [parts, syntaxHighlighting(colors)];
