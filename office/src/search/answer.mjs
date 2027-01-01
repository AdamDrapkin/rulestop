// The seam for an answer in words, to be made later by the person's own tool. Nothing is built and no model is called.
// answerer() -> null, while there is none, or a function
//   async (query: string, hits: hits of search()) -> { text: string, cites: [hit id, ...] } | null
// null means "no answer in words": the list of hits is what the person gets. `cites` may only hold ids of the hits given.
export function answerer() { return null; }
