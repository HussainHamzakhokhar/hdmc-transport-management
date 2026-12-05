import { cn } from "@/lib/utils";

/** The owner's face, logo-sized, shown next to the Jeevay Rana Brothers logo (sign-in pages,
 * left menu, phone top bar). Picture: public/owner-face.jpg. */
export default function OwnerFace({ className }: { className?: string }) {
  return (
    <img
      src="/owner-face.jpg"
      alt="Jeevay Rana Brothers owner"
      className={cn("rounded-full object-cover ring-2 ring-white/80 shadow shrink-0", className ?? "w-9 h-9")}
    />
  );
}
