# Design system

A calm, dense tool for long working days. It looks like the SQL tools that people know: a menu at the left, then tables, then the editor with the rows below it.

## Rules

1. **One accent color** (teal). Red, green, blue and amber only say how something is going.
2. **Never color alone.** A status is an icon, a word and a color.
3. **Words, not codes.** "Row limit reached (1,000 rows)", not `LIMIT_EXCEEDED`. An error says what to do next.
4. **An empty page says the next step**, with the button for it.
5. **Things that delete ask first.** The button names what it deletes, and the text says what stays.
6. **Nothing jumps.** The page keeps its shape while it loads. Loading text shows only after 300 ms.
7. **Numbers are at the right**, in a fixed-width font.
8. **Everything works with the keyboard**, and the focus is always visible. Text has a contrast of at least 4.5 to 1.
9. **Phone width works**: the page is never wider than the screen; wide tables scroll by themselves.
10. **A chart has one scale.** Lines have their own two colors, checked for color-blind readers in both themes. The arrow keys
    move through it, and **Table** shows the same numbers.
11. **No motion** for people who switched it off in their system.

## Where things are

| | |
|---|---|
| Colors, fonts, spaces | `apps/web/src/styles/tokens.css`, light and dark. No other file names a color (CI checks this) |
| Shared parts | `apps/web/src/components` |
| Icons | [Lucide](https://lucide.dev), 14 or 16 px |

A class or token that nothing uses fails CI (`scripts/check_styles.py`). After a change of the look, run `make screenshots` and `make demo`.

The look comes from [data-platform-dbtcore-ui](https://github.com/thanhphat2609/data-platform-dbtcore-ui), so both tools feel the same. The rules for access and forms were checked against the guidelines of [ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill).
