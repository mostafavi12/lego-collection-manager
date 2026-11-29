import type { CatalogSetImageItem } from "../api/types";
import { SetImageGallery } from "./SetImageGallery";

interface CatalogSetImageEditorProps {
  catalogSetId: number;
  imageUrl: string | null;
  images?: CatalogSetImageItem[];
  setNum: string | number;
  onUpdated: () => void;
  disabled?: boolean;
}

export function CatalogSetImageEditor({
  catalogSetId,
  images = [],
  setNum,
  onUpdated,
  disabled = false,
}: CatalogSetImageEditorProps) {
  return (
    <SetImageGallery
      catalogSetId={catalogSetId}
      setNum={setNum}
      images={images}
      onUpdated={onUpdated}
      disabled={disabled}
    />
  );
}
