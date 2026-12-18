export function calculateLineTotal(item) {
    const qty = Number(item?.quantity) || 0;
    const rate = Number(item?.rate) || 0;
    const base = qty * rate;
    const gstPct = Number(item?.gst) || 0;
    const gstAmount = base * (gstPct / 100);
    const labourAmount = Number(item?.labour) || 0;
    const subtotal = base + gstAmount + labourAmount;
    const marginPct = Number(item?.margin) || 0;
    const marginAmount = subtotal * (marginPct / 100);
    const total = subtotal + marginAmount;
    return {
        lineId: item?.id,
        base,
        gstAmount,
        labourAmount,
        marginAmount,
        total,
    };
}
export function calculateBoqEstimate(items) {
    const lineEstimates = items.map(calculateLineTotal);
    return lineEstimates.reduce((acc, le) => ({
        subtotal: acc.subtotal + le.base,
        gst: acc.gst + le.gstAmount,
        labour: acc.labour + le.labourAmount,
        margin: acc.margin + le.marginAmount,
        grandTotal: acc.grandTotal + le.total,
        lineEstimates: acc.lineEstimates,
    }), {
        subtotal: 0,
        gst: 0,
        labour: 0,
        margin: 0,
        grandTotal: 0,
        lineEstimates,
    });
}
export function groupEstimateByTrade(items) {
    const totals = {};
    items.forEach((item) => {
        const trade = item.tradeId ?? "miscellaneous";
        const { total } = calculateLineTotal(item);
        totals[trade] = (totals[trade] ?? 0) + total;
    });
    return totals;
}
export function groupEstimateByRoom(items) {
    const totals = {};
    items.forEach((item) => {
        const room = item.room || "General";
        const { total } = calculateLineTotal(item);
        totals[room] = (totals[room] ?? 0) + total;
    });
    return totals;
}
