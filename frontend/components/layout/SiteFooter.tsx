import { Phone } from "lucide-react";
import { cn } from "@/lib/utils";

export const CEO_NAME = "Rana Faisal Abbas";
export const CEO_PHONE = "0300 0071520";
const CEO_PHONE_LINK = "tel:+923000071520";

/** Bottom of every page: Contact Us (CEO + phone) and the developer's name.
 * `dark` = light text for pages with a photo / dark background. */
export default function SiteFooter({ dark = false, className }: { dark?: boolean; className?: string }) {
  return (
    <footer
      className={cn(
        "print:hidden w-full border-t px-4 py-4 text-center text-xs space-y-1.5",
        dark ? "border-white/20 text-white/85" : "border-gray-200 text-gray-600",
        className,
      )}
    >
      <p>
        <span className={cn("font-semibold", dark ? "text-white" : "text-gray-800")}>Contact Us</span>
        <span className="mx-1.5">·</span>
        <span>CEO</span>{" "}
        <span data-no-translate className="font-medium">{CEO_NAME}</span>
        <span className="mx-1.5">·</span>
        <a
          href={CEO_PHONE_LINK}
          data-no-translate
          className={cn("inline-flex items-center gap-1 font-semibold hover:underline", dark ? "text-accent" : "text-primary")}
        >
          <Phone className="w-3 h-3" />
          {CEO_PHONE}
        </a>
      </p>
      <p data-no-translate className={cn("font-semibold tracking-wide", dark ? "text-white" : "text-gray-700")}>
        Hussain Developers Company
      </p>
    </footer>
  );
}
