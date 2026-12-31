import { useState } from "react";
import { openLibraryCover } from "../api";
import { Cover } from "./Bindings";
import type { RackBook } from "./rackBooks";

/** A small front cover for lists: the printed one when Open Library has it, or else the cloth binding. */
export function BookCover({ book, coverId }: { book: RackBook; coverId: number | null }) {
  const [failed, setFailed] = useState<number | null>(null);
  return (
    // The title and author are written beside it.
    <span aria-hidden="true" className="book-cover relative block shrink-0 overflow-hidden rounded-sm shadow-md shadow-ink/25">
      <Cover book={book} />
      {coverId !== null && failed !== coverId && (
        <img
          src={openLibraryCover(coverId)}
          alt=""
          loading="lazy"
          onError={() => setFailed(coverId)}
          className="absolute inset-0 h-full w-full bg-sunken object-cover"
        />
      )}
    </span>
  );
}
