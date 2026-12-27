export function BrandLogo({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="spendsaathi-bg" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#096244" />
          <stop offset="55%" stopColor="#109868" />
          <stop offset="100%" stopColor="#0d9488" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="36" height="36" rx="11" fill="url(#spendsaathi-bg)" />
      <rect
        x="2.75"
        y="2.75"
        width="34.5"
        height="34.5"
        rx="10.25"
        stroke="white"
        strokeOpacity="0.18"
        strokeWidth="1.5"
      />
      {/* Stylized Rupee bars + rising trajectory arrow */}
      <path
        d="M11 12.5H23.5M11 17.5H21.5"
        stroke="white"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M13 12.5C17.2 12.5 19.5 14.4 19.5 17.2C19.5 20.1 17 21.8 12.5 21.8L19.5 28.5"
        stroke="white"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Rising creator signal & play arrow */}
      <path
        d="M22.5 24.5L28.5 18.5M28.5 18.5H24M28.5 18.5V23"
        stroke="#FCD34D"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="29" cy="12" r="2.2" fill="#FBBF24" />
    </svg>
  );
}
