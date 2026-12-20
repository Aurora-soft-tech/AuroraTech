// One rule decides the layout: "stacked" puts the copy in a card under the scene (phones, tablets held
// upright, any window about as tall as it is wide); otherwise they stand side by side.
// css/style.css uses the very same query. Change both together: if the page and the camera disagree,
// the scene moves away from text that isn't there.
const STACKED = window.matchMedia('(max-aspect-ratio: 11/10), (max-width: 760px) and (min-height: 500px)');
export const isStacked = () => STACKED.matches;
