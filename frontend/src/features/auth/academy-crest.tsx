const WREATH_LEAVES: [number, number, number][] = [
  [50, 105.5, 14],
  [39, 100, 27],
  [29, 92, 39],
  [21.5, 82, 53],
  [16.5, 70, 67],
  [14.8, 58, 82],
  [16, 46.5, 96],
  [19, 36, 106],
  [24, 27, 119],
]

function WreathBranch() {
  return (
    <g>
      <path
        d="M60 107C40 104.5 19 89 15 62 13 47 17 35 24 27"
        fill="none"
        stroke="#EAB308"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      {WREATH_LEAVES.map(([x, y, angle], index) => {
        const dx = x - 60
        const dy = y - 58
        const length = Math.hypot(dx, dy) || 1
        const ux = dx / length
        const uy = dy / length
        const outerX = x + ux * 3.4
        const outerY = y + uy * 3.4
        const innerX = x - ux * 3.4
        const innerY = y - uy * 3.4
        return (
          <g key={index}>
            <ellipse
              cx={outerX}
              cy={outerY}
              rx="5"
              ry="2.1"
              transform={`rotate(${angle + 16} ${outerX} ${outerY})`}
              fill="#EAB308"
            />
            <ellipse
              cx={innerX}
              cy={innerY}
              rx="4.4"
              ry="1.9"
              transform={`rotate(${angle - 16} ${innerX} ${innerY})`}
              fill="#D99E06"
            />
          </g>
        )
      })}
    </g>
  )
}

export function AcademyCrest({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 120 120"
      className={className}
      role="img"
      aria-label="Pinecrest Academy crest"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M60 5.5l2.9 6.1 6.6.9-4.8 4.6 1.2 6.6L60 20.5l-5.9 3.2 1.2-6.6-4.8-4.6 6.6-.9L60 5.5Z"
        fill="#EAB308"
      />
      <WreathBranch />
      <g transform="translate(120 0) scale(-1 1)">
        <WreathBranch />
      </g>

      <path
        d="M60 22 84 30.5v23.2C84 70.6 73.8 81.4 60 87.5 46.2 81.4 36 70.6 36 53.7V30.5L60 22Z"
        fill="#0C2340"
        stroke="#EAB308"
        strokeWidth="3"
        strokeLinejoin="round"
      />
      <path
        d="M60 27.5 79.5 34.4v19.3c0 14.1-8.6 23.3-19.5 28.5-10.9-5.2-19.5-14.4-19.5-28.5V34.4L60 27.5Z"
        fill="none"
        stroke="#EAB308"
        strokeOpacity="0.55"
        strokeWidth="1.2"
      />

      <path
        d="M44 51.5c5.6-2.4 11.3-2.2 16 .7v17c-4.7-2.9-10.4-3.1-16-.7v-17Z"
        fill="#FFFFFF"
      />
      <path
        d="M76 51.5c-5.6-2.4-11.3-2.2-16 .7v17c4.7-2.9 10.4-3.1 16-.7v-17Z"
        fill="#E2E8F0"
      />
      <path d="M60 52.2v17" stroke="#EAB308" strokeWidth="2" />
      <path
        d="M48.5 56.5c3.2-.9 6.4-.8 9 .3M48.5 60.8c3.2-.9 6.4-.8 9 .3M48.5 65.1c3.2-.9 6.4-.8 9 .3"
        stroke="#94A3B8"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
      <path
        d="M71.5 56.5c-3.2-.9-6.4-.8-9 .3M71.5 60.8c-3.2-.9-6.4-.8-9 .3M71.5 65.1c-3.2-.9-6.4-.8-9 .3"
        stroke="#64748B"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
    </svg>
  )
}
