import { type AnchorHTMLAttributes, type MouseEvent, useMemo, useSyncExternalStore } from "react";

/** Kinds of annotation, as they are named in addresses. */
export const ANNOTATION_KINDS = ["highlights", "notes", "bookmarks"] as const;
export type AnnotationKind = (typeof ANNOTATION_KINDS)[number];

/** Every address the app answers to. */
export type Route =
  | { page: "discover"; query: string }
  | { page: "book"; bookId: string }
  | { page: "library"; openKey: string | null }
  | { page: "annotations"; show: AnnotationKind | null; query: string }
  | { page: "reader"; editionId: string; chapter: number | null }
  | { page: "librarian" }
  | { page: "profile" }
  | { page: "sign-in" }
  | { page: "missing" };

const part = encodeURIComponent;

export const paths = {
  discover: (query = "") => (query.trim() ? `/?q=${part(query.trim())}` : "/"),
  book: (bookId: string) => `/books/${part(bookId)}`,
  library: (openKey?: string) => (openKey ? `/library/${part(openKey)}` : "/library"),
  reader: (editionId: string, chapter?: number | null) =>
    `/read/${part(editionId)}${chapter ? `/chapter/${chapter}` : ""}`,
  annotations: (show: AnnotationKind | null = null, query = "") => {
    const search = new URLSearchParams();
    if (show) search.set("show", show);
    if (query.trim()) search.set("q", query.trim());
    return `/annotations${search.size ? `?${search}` : ""}`;
  },
  librarian: "/librarian",
  profile: "/profile",
  signIn: "/sign-in"
};

export function parseRoute(pathname: string, search: string): Route {
  let parts: string[];
  try {
    parts = pathname.split("/").filter(Boolean).map(decodeURIComponent);
  } catch {
    return { page: "missing" }; // a mangled % code
  }
  const [head, id, word, number] = parts;
  if (!head) return { page: "discover", query: new URLSearchParams(search).get("q") ?? "" };
  if (head === "books" && parts.length === 2) return { page: "book", bookId: id };
  if (head === "library" && parts.length <= 2) return { page: "library", openKey: id ?? null };
  if (head === "annotations" && parts.length === 1) {
    const asked = new URLSearchParams(search);
    const show = ANNOTATION_KINDS.find((kind) => kind === asked.get("show")) ?? null;
    return { page: "annotations", show, query: asked.get("q") ?? "" };
  }
  if (head === "read" && parts.length === 2) return { page: "reader", editionId: id, chapter: null };
  if (head === "read" && parts.length === 4 && word === "chapter" && /^\d{1,6}$/.test(number)) {
    return { page: "reader", editionId: id, chapter: Number(number) };
  }
  if (parts.length === 1 && (head === "librarian" || head === "profile" || head === "sign-in")) return { page: head };
  return { page: "missing" };
}

/** Facts about one history entry that do not belong in an address someone might share. */
export interface EntryState {
  /** Where the reader was opened from, for its way back. */
  from?: "library" | "annotations";
  /** A highlight to go to once its chapter is open. */
  highlight?: string;
  /** The chapter was chosen inside the app, so it becomes the saved place. A followed link never sets this. */
  saveChapter?: boolean;
  /** The rack is one step back, so putting a book away can step back to it. */
  overRack?: boolean;
}

export type Movement = "load" | "push" | "replace" | "back-forward";

let movement: Movement = "load";
const listeners = new Set<() => void>();
const announce = () => listeners.forEach((listener) => listener());

window.addEventListener("popstate", () => {
  movement = "back-forward";
  announce();
});

/** How the current address was reached. */
export const lastMovement = () => movement;
export const entryState = (): EntryState => (window.history.state as EntryState | null) ?? {};

export function navigate(to: string, options: { replace?: boolean; state?: EntryState } = {}) {
  const same = to === window.location.pathname + window.location.search;
  movement = options.replace || same ? "replace" : "push";
  window.history[movement === "push" ? "pushState" : "replaceState"](options.state ?? {}, "", to);
  announce();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useRoute(): Route {
  const address = useSyncExternalStore(subscribe, () => window.location.pathname + window.location.search);
  return useMemo(() => {
    const [pathname, search = ""] = address.split("?", 2);
    return parseRoute(pathname, search);
  }, [address]);
}

interface LinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  href: string;
  state?: EntryState;
  /** Runs when the link is followed in this tab, not when it is opened in another. */
  onFollow?: () => void;
}

/** A real link, so it can be copied or opened in a new tab, that moves within the app without a reload. */
export function Link({ href, state, onFollow, ...rest }: LinkProps) {
  function follow(e: MouseEvent<HTMLAnchorElement>) {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(href, { state });
    onFollow?.();
  }
  return <a href={href} onClick={follow} {...rest} />;
}
