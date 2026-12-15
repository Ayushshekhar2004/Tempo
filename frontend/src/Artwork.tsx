export function Artwork() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 440 510"
      preserveAspectRatio="xMidYMid slice"
      className="absolute inset-0 size-full"
    >
      <rect width="440" height="510" fill="#183e35" />
      <circle cx="218" cy="226" r="149" fill="#ffab64" />
      <circle
        cx="218"
        cy="226"
        r="170"
        fill="none"
        stroke="#efbf85"
        opacity=".5"
      />
      <path fill="#558272" d="M0 233Q87 244 209 326Q364 206 440 205V420H0" />
      <path
        fill="#305d51"
        d="M0 282Q117 194 346 381H0M440 277Q360 276 205 365H440"
      />
      <g fill="#fff3ce">
        {[
          [65, 128, 10],
          [368, 78, 14],
          [389, 164, 6],
          [42, 194, 5],
        ].map(([x, y, r]) => (
          <path
            key={x}
            transform={`translate(${x} ${y}) scale(${r})`}
            d="M0 -1Q.1 -.1 .7 0Q.1 .1 0 1Q-.1 .1 -.7 0Q-.1 -.1 0 -1"
          />
        ))}
      </g>
      <rect y="355" width="440" height="155" fill="#93ad8c" />
      {[355, 370, 393, 431, 493].map((y, i) => {
        const end = [370, 393, 431, 493, 600][i];
        const x = (n: number, h: number) => 220 + n * (h - 290) * 0.58;
        return Array.from(
          { length: 14 },
          (_, j) =>
            j % 2 === i % 2 && (
              <polygon
                fill="#21483e"
                key={j}
                points={`${x(j - 7, y)},${y} ${x(j - 6, y)},${y} ${x(j - 6, end)},${end} ${x(j - 7, end)},${end}`}
              />
            ),
        );
      })}
      <ellipse cx="246" cy="413" rx="145" ry="13" fill="#112d28" opacity=".7" />
      <g stroke="#112d28" strokeWidth="6" strokeLinejoin="round" fill="#fff4d8">
        <path fill="#d9bb8d" d="M184 137Q276 89 327 209Q355 265 330 352H239Z" />
        <path d="M234 130L283 109L272 144Q341 200 307 361H137Q141 313 205 266L224 236Q192 256 163 245L132 269Q116 278 99 258L90 242L149 159L148 106L187 132L208 91Z" />
        <path
          fill="#d9bb8d"
          stroke="none"
          d="M146 353Q168 326 231 289Q273 259 261 206Q306 276 289 353Z"
        />
        <path
          fill="none"
          strokeLinecap="round"
          d="M224 236Q245 217 240 196M157 179L179 172M114 240L119 233M102 256L131 246"
        />
        <circle cx="168" cy="179" r="4" fill="#112d28" />
        <rect x="128" y="351" width="191" height="22" rx="11" />
        <path d="M135 373H312L332 399H114Z" />
        <rect x="106" y="394" width="234" height="20" rx="7" />
      </g>
    </svg>
  );
}
