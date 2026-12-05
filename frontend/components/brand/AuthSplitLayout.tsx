import { Check } from "lucide-react";
import { COMPANY_NAME } from "@/components/brand/BrandLogo";
import { DumperTruck } from "@/components/brand/Illustrations";
import { LanguageToggle } from "@/contexts/LanguageContext";
import OwnerFace from "@/components/brand/OwnerFace";
import SiteFooter from "@/components/layout/SiteFooter";

const FEATURES = [
  "Real-time trip, builty & fleet tracking",
  "Automated royalty, fuel & commission calculations",
  "Role-based dashboards for every stakeholder",
];

export default function AuthSplitLayout({ children, photo }: { children: React.ReactNode; photo?: string }) {
  return (
    <>
      <LanguageToggle className="fixed top-3 right-3 z-50 shadow" />
      {photo ? <PhotoLayout photo={photo}>{children}</PhotoLayout> : <SplitLayout>{children}</SplitLayout>}
    </>
  );
}

function SplitLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex bg-[var(--color-bg)]">
      {/* Left — branding panel, desktop only */}
      <div className="hidden lg:flex lg:w-[42%] xl:w-[38%] flex-col justify-between bg-gradient-to-br from-brand-950 via-brand-800 to-brand-600 px-12 py-12 text-white">
        <div className="flex items-center gap-3">
          <div className="bg-[#0B2545] rounded-lg p-1">
            <img src="/logo.png" alt="Jeevay Rana Brothers" className="h-11 w-auto object-contain" />
          </div>
          <OwnerFace className="w-10 h-10" />
          <div>
            <p className="font-bold text-lg tracking-wide leading-none">Jeevay Rana Brothers</p>
            <p className="text-brand-200 text-xs mt-1">Stone Suppliers</p>
          </div>
        </div>

        <div className="space-y-6">
          <h2 className="text-3xl font-bold leading-tight text-balance">
            Smart Transport.<br />Stronger Future.
          </h2>
          <p className="text-brand-200 text-sm max-w-sm leading-relaxed">
            End-to-end trip, royalty, and payment tracking for every
            contractor, adda, and dumper owner on one platform.
          </p>
          <ul className="space-y-3 text-sm text-brand-100">
            {FEATURES.map((f) => (
              <li key={f} className="flex items-center gap-2.5">
                <Check className="w-4 h-4 text-accent flex-shrink-0" />
                {f}
              </li>
            ))}
          </ul>
        </div>

        <p className="text-brand-300 text-xs">
          © {new Date().getFullYear()} {COMPANY_NAME}
        </p>
      </div>

      {/* Right — form panel */}
      <div className="flex-1 flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-3 justify-center mb-8">
            <div className="bg-[#0B2545] rounded-lg p-1">
              <img src="/logo.png" alt="Jeevay Rana Brothers" className="h-11 w-auto object-contain" />
            </div>
            <OwnerFace className="w-10 h-10 ring-gray-200" />
            <div>
              <p className="font-bold text-primary leading-none">Jeevay Rana Brothers</p>
              <p className="text-xs text-gray-500 mt-1">Stone Suppliers</p>
            </div>
          </div>

          <div className="bg-white rounded-2xl shadow-2xl border border-gray-300 px-8 py-8 relative overflow-hidden">
            <DumperTruck className="w-24 h-auto mx-auto -mt-2 mb-2" />
            {children}
          </div>
          <SiteFooter className="mt-6 border-t-0" />
        </div>
      </div>
    </div>
  );
}

/** Sign-in page with a photo behind it: on phones the photo fills the screen and
 * the form sits low so the picture stays visible; on desktop the photo fills the
 * left half and a blurred copy sits behind the form. */
function PhotoLayout({ children, photo }: { children: React.ReactNode; photo: string }) {
  return (
    <div className="relative min-h-screen flex bg-gray-900 overflow-hidden">
      <img src={photo} alt="" aria-hidden className="absolute inset-0 w-full h-full object-cover object-[center_30%] lg:blur-xl lg:scale-110" />
      <div className="absolute inset-0 bg-gradient-to-b from-black/30 via-transparent to-black/60 lg:bg-black/45" />

      {/* Left — photo panel, desktop only */}
      <div className="hidden lg:flex lg:w-1/2 relative">
        <img src={photo} alt="Jeevay Rana Brothers" className="absolute inset-0 w-full h-full object-cover object-[center_30%]" />
        <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/10 to-black/30" />
        <div className="relative flex flex-col justify-between w-full px-12 py-12 text-white">
          <div className="flex items-center gap-3">
            <div className="bg-[#0B2545] rounded-lg p-1">
              <img src="/logo.png" alt="Jeevay Rana Brothers" className="h-11 w-auto object-contain" />
            </div>
            <div>
              <p className="font-bold text-lg tracking-wide leading-none">Jeevay Rana Brothers</p>
              <p className="text-white/80 text-xs mt-1">Stone Suppliers</p>
            </div>
          </div>
          <div className="space-y-2">
            <h2 className="text-3xl font-bold leading-tight text-balance">Smart Transport.<br />Stronger Future.</h2>
            <p className="text-white/70 text-xs">© {new Date().getFullYear()} {COMPANY_NAME}</p>
          </div>
        </div>
      </div>

      {/* Right — form panel */}
      <div className="relative flex-1 flex flex-col lg:items-center lg:justify-center px-4 sm:px-6 pt-6 pb-8 lg:py-12">
        <div className="lg:hidden flex items-center gap-3">
          <div className="bg-[#0B2545] rounded-lg p-1">
            <img src="/logo.png" alt="Jeevay Rana Brothers" className="h-10 w-auto object-contain" />
          </div>
          <div className="text-white drop-shadow">
            <p className="font-bold leading-none">Jeevay Rana Brothers</p>
            <p className="text-xs text-white/85 mt-1">Stone Suppliers</p>
          </div>
        </div>
        <div className="flex-1 min-h-[30vh] lg:hidden" />
        <div className="w-full max-w-md mx-auto">
          <div className="bg-white/95 backdrop-blur rounded-2xl shadow-2xl border border-white/60 px-6 sm:px-8 py-7 sm:py-8">
            {children}
          </div>
          <SiteFooter dark className="mt-4 border-t-0 drop-shadow" />
        </div>
      </div>
    </div>
  );
}
