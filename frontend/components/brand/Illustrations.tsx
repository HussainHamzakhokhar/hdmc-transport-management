/** Flat business illustrations in the Jeevay Rana Brothers palette (navy + amber): dumpers,
 * loaders, crush plants, pumps, weighbridges, sites, contracts and receipts.
 * Pure SVG — no images to download, crisp on every screen, print-hidden by
 * the containers that use them. */

const NAVY = "#0B2545";
const NAVY2 = "#13395E";
const AMBER = "#F2A93B";
const AMBER2 = "#D98F1F";
const TYRE = "#1F2937";
const STEEL = "#9CA3AF";
const STONE = "#A8A29E";
const STONE2 = "#78716C";
const GLASS = "#BFDBFE";

type ArtProps = { className?: string; title?: string };

function Svg({ className, title, viewBox, children }: ArtProps & { viewBox: string; children: React.ReactNode }) {
  return (
    <svg viewBox={viewBox} className={className} role={title ? "img" : undefined} aria-hidden={title ? undefined : true}
      xmlns="http://www.w3.org/2000/svg">
      {title && <title>{title}</title>}
      {children}
    </svg>
  );
}

function Wheel({ x, y, r = 13 }: { x: number; y: number; r?: number }) {
  return (
    <g>
      <circle cx={x} cy={y} r={r} fill={TYRE} />
      <circle cx={x} cy={y} r={r * 0.42} fill={STEEL} />
      <circle cx={x} cy={y} r={r * 0.15} fill={TYRE} />
    </g>
  );
}

/** Loaded tipper dumper, facing right. viewBox 240×120. */
export function DumperTruck({ className, title, load = true }: ArtProps & { load?: boolean }) {
  return (
    <Svg viewBox="0 0 240 120" className={className} title={title}>
      <ellipse cx="125" cy="110" rx="105" ry="5" fill="#000" opacity="0.08" />
      {load && (
        <g>
          <path d="M34 42 Q60 14 92 28 Q118 10 146 26 Q162 20 172 42 Z" fill={STONE} />
          <circle cx="62" cy="30" r="4" fill={STONE2} /><circle cx="98" cy="25" r="3" fill={STONE2} />
          <circle cx="128" cy="22" r="4" fill={STONE2} /><circle cx="150" cy="33" r="3" fill={STONE2} />
          <circle cx="80" cy="36" r="3" fill="#D6D3D1" /><circle cx="115" cy="34" r="3" fill="#D6D3D1" />
        </g>
      )}
      <path d="M28 40 H176 L170 80 H38 Z" fill={NAVY} />
      <path d="M52 44 V78 M80 44 V78 M108 44 V78 M136 44 V78 M162 44 V78" stroke={NAVY2} strokeWidth="4" />
      <rect x="28" y="38" width="150" height="6" fill={NAVY2} />
      <rect x="24" y="80" width="200" height="9" rx="2" fill="#374151" />
      <path d="M178 46 H208 Q214 46 217 52 L226 70 V84 H178 Z" fill={AMBER} />
      <path d="M190 51 H207 L215 66 H190 Z" fill={GLASS} />
      <rect x="178" y="70" width="48" height="4" fill={AMBER2} />
      <rect x="222" y="76" width="8" height="8" rx="1" fill="#FDE68A" />
      <Wheel x={60} y={94} /><Wheel x={92} y={94} /><Wheel x={200} y={94} />
    </Svg>
  );
}

/** Wheel loader with a raised bucket. viewBox 220×120. */
export function Loader({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 220 120" className={className} title={title}>
      <ellipse cx="110" cy="110" rx="95" ry="5" fill="#000" opacity="0.08" />
      <path d="M150 30 L196 22 L206 44 L176 52 Z" fill={STEEL} />
      <path d="M118 66 L160 38 L168 46 L128 74 Z" fill={AMBER2} />
      <rect x="40" y="58" width="96" height="30" rx="4" fill={AMBER} />
      <path d="M58 58 V28 H96 L104 58 Z" fill={AMBER} />
      <path d="M64 34 H92 L97 54 H64 Z" fill={GLASS} />
      <rect x="20" y="66" width="22" height="18" rx="2" fill={NAVY} />
      <rect x="44" y="20" width="4" height="10" fill="#374151" />
      <Wheel x={62} y={92} r={17} /><Wheel x={122} y={92} r={17} />
    </Svg>
  );
}

/** Crush plant: hopper, conveyor and stone pile. viewBox 240×130. */
export function CrusherPlant({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 240 130" className={className} title={title}>
      <ellipse cx="120" cy="122" rx="110" ry="5" fill="#000" opacity="0.08" />
      <rect x="22" y="58" width="64" height="62" fill={NAVY} />
      <path d="M14 30 H94 L78 58 H30 Z" fill={NAVY2} />
      <rect x="34" y="72" width="14" height="14" fill={AMBER} /><rect x="58" y="72" width="14" height="14" fill={AMBER} />
      <rect x="44" y="100" width="20" height="20" fill="#374151" />
      <path d="M86 92 L190 40" stroke="#374151" strokeWidth="8" strokeLinecap="round" />
      <path d="M86 92 L190 40" stroke={STEEL} strokeWidth="2" strokeDasharray="6 6" />
      <path d="M120 92 V118 M160 66 V118" stroke="#4B5563" strokeWidth="4" />
      <path d="M160 120 Q190 44 236 120 Z" fill={STONE} />
      <circle cx="186" cy="90" r="4" fill={STONE2} /><circle cx="204" cy="104" r="4" fill={STONE2} />
      <circle cx="176" cy="108" r="3" fill="#D6D3D1" /><circle cx="214" cy="114" r="3" fill="#D6D3D1" />
      <circle cx="190" cy="44" r="3" fill={STONE2} /><circle cx="196" cy="56" r="2.5" fill={STONE2} />
    </Svg>
  );
}

/** Diesel pump with hose. viewBox 140×140. */
export function FuelPump({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 140 140" className={className} title={title}>
      <ellipse cx="70" cy="132" rx="55" ry="5" fill="#000" opacity="0.08" />
      <rect x="30" y="18" width="62" height="110" rx="6" fill={AMBER} />
      <rect x="38" y="28" width="46" height="30" rx="3" fill={NAVY} />
      <text x="61" y="48" textAnchor="middle" fontSize="13" fontWeight="700" fill={AMBER} fontFamily="monospace">D</text>
      <rect x="40" y="66" width="42" height="8" rx="2" fill={AMBER2} />
      <rect x="40" y="80" width="42" height="8" rx="2" fill={AMBER2} />
      <rect x="24" y="120" width="74" height="10" rx="2" fill={NAVY} />
      <path d="M92 40 H106 Q114 40 114 48 V96 Q114 104 106 104" stroke={TYRE} strokeWidth="5" fill="none" strokeLinecap="round" />
      <rect x="98" y="98" width="14" height="22" rx="3" fill={NAVY2} />
    </Svg>
  );
}

/** Weighbridge with a truck on it. viewBox 240×120. */
export function Weighbridge({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 240 120" className={className} title={title}>
      <rect x="10" y="98" width="220" height="12" fill="#4B5563" />
      <rect x="10" y="96" width="220" height="4" fill={AMBER} />
      <g transform="translate(20 4) scale(0.8)"><DumperTruckBody /></g>
      <rect x="196" y="40" width="34" height="56" rx="3" fill={NAVY} />
      <rect x="201" y="46" width="24" height="14" rx="2" fill="#10B981" />
      <text x="213" y="57" textAnchor="middle" fontSize="9" fontWeight="700" fill="#052e16" fontFamily="monospace">42.1t</text>
    </Svg>
  );
}

function DumperTruckBody() {
  return (
    <g>
      <path d="M34 42 Q60 14 92 28 Q118 10 146 26 Q162 20 172 42 Z" fill={STONE} />
      <path d="M28 40 H176 L170 80 H38 Z" fill={NAVY} />
      <rect x="24" y="80" width="200" height="9" rx="2" fill="#374151" />
      <path d="M178 46 H208 Q214 46 217 52 L226 70 V84 H178 Z" fill={AMBER} />
      <path d="M190 51 H207 L215 66 H190 Z" fill={GLASS} />
      <Wheel x={60} y={94} /><Wheel x={92} y={94} /><Wheel x={200} y={94} />
    </g>
  );
}

/** Contract clipboard with a hard hat. viewBox 160×140. */
export function ContractArt({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 160 140" className={className} title={title}>
      <ellipse cx="80" cy="132" rx="60" ry="5" fill="#000" opacity="0.08" />
      <rect x="28" y="16" width="84" height="110" rx="6" fill={NAVY} />
      <rect x="36" y="26" width="68" height="94" rx="3" fill="#F9FAFB" />
      <rect x="52" y="10" width="36" height="14" rx="4" fill={STEEL} />
      <path d="M46 46 H94 M46 60 H94 M46 74 H82" stroke="#CBD5E1" strokeWidth="5" strokeLinecap="round" />
      <path d="M46 98 L56 108 L76 88" stroke="#10B981" strokeWidth="6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M96 116 Q96 88 124 88 Q152 88 152 116 Z" fill={AMBER} />
      <rect x="90" y="114" width="68" height="8" rx="3" fill={AMBER2} />
      <rect x="120" y="84" width="8" height="12" rx="2" fill={AMBER2} />
    </Svg>
  );
}

/** Receipt with rupee coins. viewBox 160×140. */
export function ReceiptArt({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 160 140" className={className} title={title}>
      <ellipse cx="80" cy="132" rx="60" ry="5" fill="#000" opacity="0.08" />
      <path d="M26 12 H104 V124 L94 116 L84 124 L74 116 L64 124 L54 116 L44 124 L34 116 L26 124 Z" fill="#F9FAFB" stroke="#CBD5E1" strokeWidth="2" />
      <path d="M38 32 H92 M38 46 H92 M38 60 H76" stroke="#CBD5E1" strokeWidth="5" strokeLinecap="round" />
      <path d="M38 84 H92" stroke={NAVY} strokeWidth="6" strokeLinecap="round" />
      <ellipse cx="120" cy="118" rx="26" ry="9" fill={AMBER2} />
      <ellipse cx="120" cy="110" rx="26" ry="9" fill={AMBER} />
      <ellipse cx="120" cy="100" rx="26" ry="9" fill={AMBER2} />
      <ellipse cx="120" cy="92" rx="26" ry="9" fill={AMBER} />
      <text x="120" y="96" textAnchor="middle" fontSize="10" fontWeight="800" fill={NAVY}>Rs</text>
    </Svg>
  );
}

/** Construction site: building frame and tower crane. viewBox 200×140. */
export function SiteArt({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 200 140" className={className} title={title}>
      <path d="M40 132 V20 M40 22 H180 M40 22 L22 40 M40 30 L180 24" stroke={AMBER} strokeWidth="5" fill="none" />
      <path d="M150 24 V54" stroke="#374151" strokeWidth="2" />
      <rect x="140" y="54" width="20" height="12" fill={NAVY2} />
      <rect x="26" y="132" width="28" height="6" fill={NAVY} />
      <g fill="none" stroke={NAVY} strokeWidth="5">
        <rect x="80" y="60" width="90" height="72" />
        <path d="M80 84 H170 M80 108 H170 M110 60 V132 M140 60 V132" />
      </g>
    </Svg>
  );
}

/** A worker with a hard hat — for people pages (drivers, owners, users). viewBox 140×140. */
export function WorkerArt({ className, title }: ArtProps) {
  return (
    <Svg viewBox="0 0 140 140" className={className} title={title}>
      <ellipse cx="70" cy="134" rx="45" ry="5" fill="#000" opacity="0.08" />
      <path d="M30 132 Q30 86 70 86 Q110 86 110 132 Z" fill={NAVY} />
      <path d="M56 88 L70 112 L84 88" fill={AMBER} />
      <rect x="48" y="98" width="8" height="34" fill={AMBER} opacity="0.85" />
      <rect x="84" y="98" width="8" height="34" fill={AMBER} opacity="0.85" />
      <circle cx="70" cy="62" r="22" fill="#D6A27A" />
      <path d="M44 56 Q44 30 70 30 Q96 30 96 56 Z" fill={AMBER} />
      <rect x="40" y="54" width="60" height="7" rx="3" fill={AMBER2} />
    </Svg>
  );
}

/** Long panorama: hills, crusher, crane, road and a dumper driving across.
 * Meant to sit in a short wide strip (it slices to fit). */
export function RoadScene({ className, animate = true }: { className?: string; animate?: boolean }) {
  return (
    <svg viewBox="0 0 1200 120" preserveAspectRatio="xMidYMax slice" className={className} aria-hidden="true"
      xmlns="http://www.w3.org/2000/svg">
      <path d="M0 88 Q120 40 260 74 T540 64 T820 70 T1200 58 V120 H0 Z" fill="#C5D4E8" opacity="0.55" />
      <path d="M0 98 Q160 66 330 90 T700 84 T1000 92 T1200 80 V120 H0 Z" fill="#9FB8D9" opacity="0.55" />
      <g transform="translate(120 34) scale(0.48)" opacity="0.9"><CrusherShape /></g>
      <g opacity="0.85">
        <path d="M960 100 V22 M960 24 H1090 M960 30 L1090 26" stroke={AMBER} strokeWidth="3" fill="none" />
        <path d="M1060 26 V48" stroke="#374151" strokeWidth="1.5" />
        <g fill="none" stroke={NAVY2} strokeWidth="3">
          <rect x="1000" y="58" width="70" height="42" /><path d="M1000 72 H1070 M1000 86 H1070 M1023 58 V100 M1047 58 V100" />
        </g>
      </g>
      <rect x="0" y="100" width="1200" height="20" fill="#374151" />
      <path d="M0 110 H1200" stroke={AMBER} strokeWidth="2" strokeDasharray="24 18" />
      <g className={animate ? "hdmc-drive" : undefined}>
        <g transform="translate(0 52) scale(0.42)"><DumperTruckBody /></g>
      </g>
    </svg>
  );
}

function CrusherShape() {
  return (
    <g>
      <rect x="22" y="58" width="64" height="62" fill={NAVY} />
      <path d="M14 30 H94 L78 58 H30 Z" fill={NAVY2} />
      <rect x="34" y="72" width="14" height="14" fill={AMBER} /><rect x="58" y="72" width="14" height="14" fill={AMBER} />
      <path d="M86 92 L190 40" stroke="#374151" strokeWidth="8" strokeLinecap="round" />
      <path d="M160 120 Q190 44 236 120 Z" fill={STONE} />
    </g>
  );
}

export type ArtName = "truck" | "loader" | "crusher" | "pump" | "weighbridge" | "contract" | "receipt" | "site" | "worker";

export function Art({ name, className }: { name: ArtName; className?: string }) {
  switch (name) {
    case "loader": return <Loader className={className} />;
    case "crusher": return <CrusherPlant className={className} />;
    case "pump": return <FuelPump className={className} />;
    case "weighbridge": return <Weighbridge className={className} />;
    case "contract": return <ContractArt className={className} />;
    case "receipt": return <ReceiptArt className={className} />;
    case "site": return <SiteArt className={className} />;
    case "worker": return <WorkerArt className={className} />;
    default: return <DumperTruck className={className} />;
  }
}
