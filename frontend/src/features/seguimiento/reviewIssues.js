/** El historial llega del más reciente al más antiguo; las aprobaciones cierran devoluciones anteriores. */
export function visibleReviewIssues(item, user, correctionIssues = []) {
  if (correctionIssues?.length) return correctionIssues;
  if (!item) return [];
  const history = item.history || [];
  const returnIndex = history.findIndex((event) => event.action === 'return');
  if (returnIndex === -1 || history.slice(0, returnIndex).some((event) => event.action === 'approve')) return [];
  const lastReturn = history[returnIndex];
  const ownerCorrecting = item.state === 'correction' && item.owner === user.id;
  const originalReviewer = item.can_review && lastReturn.actor__username === user.username;
  return ownerCorrecting || originalReviewer ? lastReturn.snapshot?.issues || [] : [];
}
