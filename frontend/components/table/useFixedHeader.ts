"use client";
// Where a copy of the data table's header goes while the window is scrolled into the table. The web2py
// page keeps the header in view with a clone of it fixed at the top of the window (views/default/table.load);
// this is the same rule. A CSS sticky header cannot do it: the table scrolls sideways in a box, and a
// sticky header sticks to that box, which never scrolls up or down, instead of to the window.
import {useEffect, useState, type RefObject} from "react";

export type FixedHeader = {
    // the box's visible width, where the copy sits, in window coordinates
    left: number;
    width: number;
    // the table's place in the box (centred, or scrolled sideways), so the copy's columns sit over the table's
    marginLeft: number;
    tableWidth: number;
    cellWidths: number[];
};

function same(a: FixedHeader | null, b: FixedHeader): boolean {
    return (
        a !== null &&
        a.left === b.left &&
        a.width === b.width &&
        a.marginLeft === b.marginLeft &&
        a.tableWidth === b.tableWidth &&
        a.cellWidths.length === b.cellWidths.length &&
        a.cellWidths.every((w, i) => w === b.cellWidths[i])
    );
}

// null while the table's own header is on the screen, or the table is past. `data` is whatever the table
// shows: a change to it measures again (the ResizeObserver catches the rest: rows loading, the window).
export function useFixedHeader(
    boxRef: RefObject<HTMLDivElement | null>,
    tableRef: RefObject<HTMLTableElement | null>,
    data: unknown,
): FixedHeader | null {
    const [header, setHeader] = useState<FixedHeader | null>(null);
    useEffect(() => {
        const box = boxRef.current;
        const table = tableRef.current;
        if (!box || !table) {
            setHeader(null);
            return;
        }
        let frame = 0;
        const measure = () => {
            frame = 0;
            const thead = table.tHead;
            const rect = table.getBoundingClientRect();
            const boxRect = box.getBoundingClientRect();
            const headerHeight = thead ? thead.getBoundingClientRect().height : 0;
            // the web2py rule: the copy shows once the table's top has scrolled off, and goes when the
            // table's end comes up under it
            if (!thead || rect.top >= 0 || rect.bottom <= headerHeight) {
                setHeader(null);
                return;
            }
            const next: FixedHeader = {
                left: boxRect.left,
                width: box.clientWidth,
                marginLeft: rect.left - boxRect.left,
                tableWidth: rect.width,
                cellWidths: Array.from(thead.rows[0]?.cells ?? [], (cell) => cell.getBoundingClientRect().width),
            };
            setHeader((current) => (same(current, next) ? current : next));
        };
        // one measurement a frame, however many events ask for it
        const schedule = () => {
            if (!frame) frame = requestAnimationFrame(measure);
        };
        measure();
        window.addEventListener("scroll", schedule, {passive: true});
        window.addEventListener("resize", schedule);
        box.addEventListener("scroll", schedule, {passive: true});
        const observer = new ResizeObserver(schedule);
        observer.observe(table);
        return () => {
            window.removeEventListener("scroll", schedule);
            window.removeEventListener("resize", schedule);
            box.removeEventListener("scroll", schedule);
            observer.disconnect();
            if (frame) cancelAnimationFrame(frame);
        };
    }, [boxRef, tableRef, data]);
    return header;
}
