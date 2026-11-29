import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SetImageGallery } from "./SetImageGallery";

vi.mock("../api/client", () => ({
  mediaUrl: (url: string | null) => url,
  uploadCatalogSetGalleryImage: vi.fn(),
  replaceCatalogSetGalleryImage: vi.fn(),
  deleteCatalogSetGalleryImage: vi.fn(),
}));

import {
  deleteCatalogSetGalleryImage,
  uploadCatalogSetGalleryImage,
} from "../api/client";

describe("SetImageGallery", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows thumbnails and opens enlarge on click", async () => {
    const user = userEvent.setup();
    render(
      <SetImageGallery
        catalogSetId={7}
        setNum={6024}
        images={[
          {
            id: 1,
            position: 0,
            source: "rebrickable",
            image_url: "/api/catalog-sets/7/images/1",
          },
        ]}
        onUpdated={() => undefined}
        disabled
      />,
    );

    expect(screen.getByText("Rebrickable")).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: /enlarge set 6024 photo 1/i }),
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("uploads and deletes in edit mode", async () => {
    const user = userEvent.setup();
    const onUpdated = vi.fn();
    vi.mocked(uploadCatalogSetGalleryImage).mockResolvedValue({
      id: 2,
      position: 0,
      source: "user",
      image_url: "/api/catalog-sets/7/images/2",
    });
    vi.mocked(deleteCatalogSetGalleryImage).mockResolvedValue({ image_url: null });

    const { rerender } = render(
      <SetImageGallery
        catalogSetId={7}
        setNum={6024}
        images={[]}
        onUpdated={onUpdated}
        disabled={false}
      />,
    );

    const file = new File([new Uint8Array([1, 2, 3])], "box.png", {
      type: "image/png",
    });
    const input = document.querySelector('input[type="file"]');
    expect(input).toBeTruthy();
    await user.upload(input as HTMLInputElement, file);
    expect(uploadCatalogSetGalleryImage).toHaveBeenCalled();
    expect(onUpdated).toHaveBeenCalled();

    rerender(
      <SetImageGallery
        catalogSetId={7}
        setNum={6024}
        images={[
          {
            id: 2,
            position: 0,
            source: "user",
            image_url: "/api/catalog-sets/7/images/2",
          },
        ]}
        onUpdated={onUpdated}
        disabled={false}
      />,
    );
    await user.click(screen.getByRole("button", { name: /^delete$/i }));
    expect(deleteCatalogSetGalleryImage).toHaveBeenCalledWith(7, 2);
  });
});
