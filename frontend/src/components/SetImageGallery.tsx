import { useId, useRef, useState } from "react";

import {
  deleteCatalogSetGalleryImage,
  mediaUrl,
  replaceCatalogSetGalleryImage,
  uploadCatalogSetGalleryImage,
} from "../api/client";
import type { CatalogSetImageItem } from "../api/types";
import { ImageLightbox } from "./ImageLightbox";

const MAX_SET_IMAGES = 5;

interface SetImageGalleryProps {
  catalogSetId: number;
  setNum: string | number;
  images: CatalogSetImageItem[];
  onUpdated: () => void;
  disabled?: boolean;
}

export function SetImageGallery({
  catalogSetId,
  setNum,
  images,
  onUpdated,
  disabled = false,
}: SetImageGalleryProps) {
  const inputId = useId();
  const fileRef = useRef<HTMLInputElement>(null);
  const replaceTargetRef = useRef<number | null>(null);
  const [enlargedUrl, setEnlargedUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canAdd = !disabled && images.length < MAX_SET_IMAGES;

  async function onFileSelected(file: File | undefined) {
    if (!file) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const replaceId = replaceTargetRef.current;
      replaceTargetRef.current = null;
      if (replaceId != null) {
        await replaceCatalogSetGalleryImage(catalogSetId, replaceId, file);
      } else {
        await uploadCatalogSetGalleryImage(catalogSetId, file);
      }
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
      if (fileRef.current) {
        fileRef.current.value = "";
      }
    }
  }

  function startAdd() {
    replaceTargetRef.current = null;
    fileRef.current?.click();
  }

  function startReplace(imageId: number) {
    replaceTargetRef.current = imageId;
    fileRef.current?.click();
  }

  async function removeImage(imageId: number) {
    setBusy(true);
    setError(null);
    try {
      await deleteCatalogSetGalleryImage(catalogSetId, imageId);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="set-image-gallery">
      <div className="set-image-gallery__thumbs" role="list">
        {images.length === 0 ? (
          <div className="set-image-gallery__placeholder" role="listitem">
            No set photo
          </div>
        ) : (
          images.map((image) => {
            const src = mediaUrl(image.image_url);
            return (
              <div
                key={image.id}
                className="set-image-gallery__item"
                role="listitem"
              >
                <button
                  type="button"
                  className="set-image-gallery__thumb"
                  onClick={() => setEnlargedUrl(src)}
                  aria-label={`Enlarge set ${setNum} photo ${image.position + 1}`}
                >
                  <img
                    src={src ?? undefined}
                    alt={`Set ${setNum} photo ${image.position + 1}`}
                  />
                  {image.source === "rebrickable" && (
                    <span className="set-image-gallery__badge">Rebrickable</span>
                  )}
                </button>
                {!disabled && (
                  <div className="set-image-gallery__item-actions">
                    <button
                      type="button"
                      className="btn btn--small"
                      disabled={busy}
                      onClick={() => startReplace(image.id)}
                    >
                      Replace
                    </button>
                    <button
                      type="button"
                      className="btn btn--small"
                      disabled={busy}
                      onClick={() => void removeImage(image.id)}
                    >
                      Delete
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {!disabled && (
        <div className="set-image-gallery__actions">
          <input
            id={inputId}
            ref={fileRef}
            type="file"
            accept="image/jpeg,image/png"
            hidden
            onChange={(e) => void onFileSelected(e.target.files?.[0])}
          />
          <button
            type="button"
            className="btn btn--small"
            disabled={!canAdd || busy}
            onClick={startAdd}
          >
            {busy ? "Working…" : `Add photo (${images.length}/${MAX_SET_IMAGES})`}
          </button>
        </div>
      )}

      {error && <p className="form-error">{error}</p>}

      {enlargedUrl && (
        <ImageLightbox
          src={enlargedUrl}
          alt={`Set ${setNum}`}
          onClose={() => setEnlargedUrl(null)}
        />
      )}
    </div>
  );
}
