import type { ReactNode } from "react";

import type { TripDetail } from "../../../api/trips";

/** The drawings the server knows (domain/covers.py), through the API types: a name
 * there without a drawing here fails the build. */
export type CoverName = NonNullable<TripDetail["cover"]>;

/** One cover: a bold ground and one thing the place is known for, drawn flat, like the
 * covers of a shelf of travel books. Drawn in a 400 × 130 box, centred on x = 200, in the
 * top two thirds (the trip's card covers the rest). */
export interface Art {
  ground: string;
  draw: () => ReactNode;
}

/** An arched window: a rectangle with a round top. */
const arch = (x: number, y: number, w: number, h: number) =>
  `M${x} ${y + h}V${y + w / 2}A${w / 2} ${w / 2} 0 0 1 ${x + w} ${y + w / 2}V${y + h}Z`;

const leaf = (x: number, y: number, length: number, turn: number, fill: string) => (
  <path
    d={`M0 0Q${length / 2} ${-length / 3} ${length} 0Q${length / 2} ${length / 3} 0 0Z`}
    transform={`translate(${x} ${y}) rotate(${turn})`}
    fill={fill}
  />
);

export const ART = {
  lemons: {
    ground: "#E7773D",
    draw: () => (
      <g transform="translate(0 10)">
        <path d="M168 18Q196 10 232 20" stroke="#6B4A2B" strokeWidth="3" fill="none" />
        {leaf(196, 16, 34, 32, "#382821")}
        {leaf(206, 17, 30, -24, "#382821")}
        {leaf(178, 17, 26, 58, "#382821")}
        <g fill="#F8D648">
          <ellipse cx="183" cy="52" rx="19" ry="15" transform="rotate(-18 183 52)" />
          <circle cx="168" cy="60" r="4" />
          <ellipse cx="219" cy="57" rx="18" ry="14" transform="rotate(14 219 57)" />
          <circle cx="235" cy="64" r="3.5" />
        </g>
        <ellipse cx="178" cy="47" rx="6" ry="3" fill="#FCEB9A" transform="rotate(-18 178 47)" />
      </g>
    ),
  },
  colosseum: {
    ground: "#EBC27E",
    draw: () => (
      <>
        <path d="M132 96V34Q200 16 268 34V58L256 58V70L244 70V96Z" fill="#C0643F" />
        <path d="M132 40Q200 23 268 40" stroke="#A04F31" strokeWidth="3" fill="none" />
        <g fill="#7E3A23">
          {[46, 64, 82].flatMap((y, row) =>
            Array.from({ length: row === 0 ? 8 : 7 }, (_, i) => (
              <path key={`${y}-${i}`} d={arch(140 + i * 15 + (row ? 7 : 0), y, 8, 12)} />
            )),
          )}
        </g>
      </>
    ),
  },
  fuji: {
    ground: "#F3D6DB",
    draw: () => (
      <>
        <circle cx="238" cy="34" r="19" fill="#E2483B" />
        <path d="M128 98L188 34Q200 24 212 34L272 98Z" fill="#4F74B5" />
        <path
          d="M176 47L188 34Q200 24 212 34L224 47L215 43L207 51L199 43L191 51L184 44Z"
          fill="#FFFFFF"
        />
      </>
    ),
  },
  eiffel: {
    ground: "#2D4C8C",
    draw: () => (
      <g fill="#F5E6C6">
        <path d="M198 6H202L204 30H196Z" />
        <path d="M195 30H205L211 58H189Z" />
        <rect x="191" y="28" width="18" height="4" rx="1" />
        <rect x="185" y="56" width="30" height="5" rx="1" />
        <path d="M189 61H211L232 104H216Q200 80 184 104H168Z" />
        <circle cx="240" cy="22" r="7" />
      </g>
    ),
  },
  oranges: {
    ground: "#F5CC48",
    draw: () => (
      <>
        {leaf(200, 22, 30, -40, "#382821")}
        {leaf(198, 24, 28, 200, "#382821")}
        <circle cx="184" cy="56" r="20" fill="#EE7A2B" />
        <circle cx="219" cy="62" r="17" fill="#F28C36" />
        <circle cx="177" cy="49" r="5" fill="#F7A660" />
        <g fill="#FFFFFF">
          <circle cx="232" cy="28" r="4" />
          <circle cx="239" cy="31" r="4" />
          <circle cx="235" cy="37" r="4" />
          <circle cx="228" cy="35" r="4" />
        </g>
        <circle cx="234" cy="33" r="2.5" fill="#F5CC48" />
      </>
    ),
  },
  sagrada: {
    ground: "#F2D49B",
    draw: () => (
      <g fill="#B8673E">
        {[
          [170, 40],
          [186, 22],
          [214, 22],
          [230, 40],
        ].map(([x, top]) => (
          <path
            key={x}
            d={`M${x - 8} 100V${top + 22}Q${x - 8} ${top} ${x} ${top - 8}Q${x + 8} ${top} ${x + 8} ${top + 22}V100Z`}
          />
        ))}
        <rect x="160" y="74" width="80" height="26" />
        <g fill="#F2D49B">
          {[170, 186, 214, 230].map((x) => (
            <circle key={x} cx={x} cy={x === 186 || x === 214 ? 40 : 56} r="2.5" />
          ))}
          <path d={arch(193, 80, 14, 20)} />
        </g>
      </g>
    ),
  },
  amphora: {
    ground: "#7FB6DE",
    draw: () => (
      <>
        <path
          d="M190 14H210V22Q226 32 226 56Q226 84 206 96H194Q174 84 174 56Q174 32 190 22Z"
          fill="#F6F0E4"
        />
        <path
          d="M190 24Q176 26 178 40M210 24Q224 26 222 40"
          stroke="#F6F0E4"
          strokeWidth="4"
          fill="none"
        />
        <rect x="176" y="50" width="48" height="8" fill="#2C5D8E" />
        <path
          d="M184 66L190 72L196 66L202 72L208 66L214 72"
          stroke="#2C5D8E"
          strokeWidth="2.5"
          fill="none"
        />
        {leaf(236, 70, 20, -30, "#382821")}
        {leaf(234, 80, 18, 20, "#382821")}
      </>
    ),
  },
  lotus: {
    ground: "#F2B3C6",
    draw: () => (
      <>
        <path d="M150 92Q200 108 250 92Q200 82 150 92Z" fill="#382821" />
        <path d="M200 20Q218 48 200 80Q182 48 200 20Z" fill="#FBEFF3" />
        <path d="M200 80Q176 70 168 38Q194 46 200 80Z" fill="#F7D9E2" />
        <path d="M200 80Q224 70 232 38Q206 46 200 80Z" fill="#F7D9E2" />
        <path d="M200 82Q170 84 150 62Q182 58 200 82Z" fill="#EE93AE" />
        <path d="M200 82Q230 84 250 62Q218 58 200 82Z" fill="#EE93AE" />
      </>
    ),
  },
  cactus: {
    ground: "#DE4279",
    draw: () => (
      <g fill="#382821">
        <rect x="190" y="22" width="20" height="80" rx="10" />
        <path
          d="M190 64H176Q168 64 168 56V40"
          stroke="#382821"
          strokeWidth="14"
          strokeLinecap="round"
          fill="none"
        />
        <path
          d="M210 54H224Q232 54 232 46V32"
          stroke="#382821"
          strokeWidth="14"
          strokeLinecap="round"
          fill="none"
        />
        <circle cx="200" cy="20" r="7" fill="#F6C94A" />
        <circle cx="200" cy="20" r="3" fill="#E8833A" />
      </g>
    ),
  },
  palm: {
    ground: "#D6502E",
    draw: () => (
      <>
        <circle cx="214" cy="46" r="28" fill="#F2B43F" />
        <path d="M192 102Q196 64 190 34" stroke="#4A2A1C" strokeWidth="6" fill="none" />
        <g fill="#4A2A1C">
          {leaf(190, 34, 34, -160, "#4A2A1C")}
          {leaf(190, 34, 34, -20, "#4A2A1C")}
          {leaf(190, 34, 30, -120, "#4A2A1C")}
          {leaf(190, 34, 30, -60, "#4A2A1C")}
          {leaf(190, 34, 26, 160, "#4A2A1C")}
          {leaf(190, 34, 26, 20, "#4A2A1C")}
        </g>
      </>
    ),
  },
  sardines: {
    ground: "#F4CF4C",
    draw: () => (
      <g>
        {[26, 50, 74].map((y, i) => (
          <g key={y} transform={`translate(${i % 2 ? 6 : -6} 0)`}>
            <path d={`M164 ${y}Q196 ${y - 12} 228 ${y}Q196 ${y + 12} 164 ${y}Z`} fill="#3C6FA8" />
            <path d={`M228 ${y}L242 ${y - 8}V${y + 8}Z`} fill="#3C6FA8" />
            <circle cx="172" cy={y - 1} r="1.8" fill="#F4CF4C" />
            <path
              d={`M180 ${y + 2}Q200 ${y - 2} 220 ${y + 2}`}
              stroke="#9CC0E6"
              strokeWidth="1.5"
              fill="none"
            />
          </g>
        ))}
      </g>
    ),
  },
  sun: {
    ground: "#382821",
    draw: () => (
      <g fill="#F7D33F">
        <circle cx="200" cy="52" r="20" />
        {Array.from({ length: 12 }, (_, i) => (
          <path key={i} d="M196 24L200 12L204 24Z" transform={`rotate(${i * 30} 200 52)`} />
        ))}
      </g>
    ),
  },
  frangipani: {
    ground: "#C7B7E5",
    draw: () => (
      <>
        {Array.from({ length: 5 }, (_, i) => (
          <ellipse
            key={i}
            cx="200"
            cy="34"
            rx="10"
            ry="20"
            fill="#FFFDF8"
            transform={`rotate(${i * 72 + 18} 200 54)`}
          />
        ))}
        <circle cx="200" cy="54" r="9" fill="#F6C64A" />
        {leaf(236, 84, 28, -20, "#382821")}
      </>
    ),
  },
  phonebox: {
    ground: "#8EC0D9",
    draw: () => (
      <>
        <path d="M180 26Q180 12 200 12Q220 12 220 26V102H180Z" fill="#D5332C" />
        <rect x="184" y="24" width="32" height="6" fill="#382821" />
        <g fill="#F7E9C9">
          {[36, 50, 64].flatMap((y) =>
            [186, 197, 208].map((x) => <rect key={`${x}-${y}`} x={x} y={y} width="7" height="9" />),
          )}
        </g>
      </>
    ),
  },
  liberty: {
    ground: "#98C5E8",
    draw: () => (
      <g>
        <circle cx="221" cy="40" r="25" fill="#FFE292" />
        <path fill="#FDF3DF" d="M148 72h28q-5-9-12-5-9-9-16 5m83 9h29q-6-8-12-5-8-8-17 5" />
        <path fill="#213F70" d="M175 111h50v-5h-5l-3-13h-34l-3 13h-5z" />
        <path fill="#F8C39B" d="M181 92h38v5h-38zM177 105h46v3h-46z" />
        <path fill="#276E91" d="M184 92l6-32-12-29 6-2 14 22h10l10 8 1 16-6 1 3 16z" />
        <path fill="#408FAF" d="M183 30l16 23-8 11-12-33zm19 21l-14 39 18-24 4 26h6l-5-35z" />
        <path
          fill="#174D79"
          d="M193 51l1-12-10-5 11 1-6-10 9 8 3-14 2 14 10-9-6 12 12-2-11 6 1 12z"
        />
        <path fill="#75BED2" d="M196 40q5-4 10 0l-1 8-4 5-4-5zM190 61l18-10-16 17z" />
        <path fill="#194A73" d="M175 23h12l-4 9h-5zM204 70l10-15 8 4-9 16z" />
        <path fill="#ED6536" d="M178 23q-6-5 4-16-1 8 3 9 3 5-2 7z" />
        <path fill="#FFE292" d="M179 23l2-7 2 7z" />
      </g>
    ),
  },
  skyline: {
    ground: "#F3A15A",
    draw: () => (
      <g fill="#2C3A4C">
        <rect x="150" y="56" width="18" height="50" />
        <rect x="170" y="40" width="16" height="66" />
        <path d="M188 34H202V24H206V8H208V24H212V34H214V106H188Z" />
        <rect x="216" y="48" width="18" height="58" />
        <rect x="236" y="62" width="16" height="44" />
        <circle cx="244" cy="26" r="9" fill="#FBE3B0" />
      </g>
    ),
  },
  pomegranate: {
    ground: "#382821",
    draw: () => (
      <g transform="translate(0 8)">
        {leaf(204, 22, 26, -50, "#64534d")}
        <circle cx="200" cy="58" r="26" fill="#D7363D" />
        <path d="M190 34L194 26L200 32L206 26L210 34Z" fill="#D7363D" />
        <circle cx="191" cy="50" r="6" fill="#E8636A" />
      </g>
    ),
  },
  hat: {
    ground: "#382821",
    draw: () => (
      <>
        <path d="M140 74Q200 4 260 74Q200 86 140 74Z" fill="#F2D598" />
        <path
          d="M156 66Q200 20 244 66M172 56Q200 28 228 56"
          stroke="#D9B470"
          strokeWidth="2"
          fill="none"
        />
        <path d="M150 76Q200 90 250 76" stroke="#B88A4A" strokeWidth="3" fill="none" />
      </>
    ),
  },
  houses: {
    ground: "#7FB2C9",
    draw: () => (
      <>
        {[
          [160, 30, "#C65A3A"],
          [184, 18, "#2F4858"],
          [208, 26, "#E2A541"],
          [232, 36, "#7A4E3A"],
        ].map(([x, top, fill]) => (
          <g key={x as number}>
            <path
              d={`M${x} 104V${(top as number) + 12}L${(x as number) + 12} ${top}L${(x as number) + 24} ${(top as number) + 12}V104Z`}
              fill={fill as string}
            />
            <g fill="#F6EEDC">
              <rect x={(x as number) + 5} y={(top as number) + 20} width="5" height="8" />
              <rect x={(x as number) + 14} y={(top as number) + 20} width="5" height="8" />
              <rect x={(x as number) + 5} y={(top as number) + 36} width="5" height="8" />
              <rect x={(x as number) + 14} y={(top as number) + 36} width="5" height="8" />
            </g>
          </g>
        ))}
      </>
    ),
  },
  pyramids: {
    ground: "#EF8A26",
    draw: () => (
      <>
        <circle cx="236" cy="30" r="14" fill="#FCE49A" />
        <path d="M150 96L196 36L242 96Z" fill="#F6D6A0" />
        <path d="M196 36L242 96H212Z" fill="#E2B576" />
        <path d="M222 96L248 62L274 96Z" fill="#F6D6A0" />
        <path d="M248 62L274 96H258Z" fill="#E2B576" />
      </>
    ),
  },
  olives: {
    ground: "#3F7CC2",
    draw: () => (
      <>
        <path d="M160 30Q200 44 242 76" stroke="#5B4632" strokeWidth="3" fill="none" />
        {leaf(176, 36, 26, -30, "#382821")}
        {leaf(196, 44, 26, 40, "#382821")}
        {leaf(214, 54, 26, -20, "#382821")}
        {leaf(230, 66, 22, 50, "#382821")}
        <ellipse cx="190" cy="56" rx="7" ry="9" fill="#64534d" />
        <ellipse cx="222" cy="74" rx="7" ry="9" fill="#64534d" />
      </>
    ),
  },
  peaks: {
    ground: "#D43F3F",
    draw: () => (
      <>
        <path d="M130 100L180 36L214 80L236 54L276 100Z" fill="#FFFFFF" />
        <path d="M180 36L214 80L196 100H170L188 70Z" fill="#E9E4E0" />
        <path d="M236 54L276 100H252Z" fill="#E9E4E0" />
      </>
    ),
  },
  balloon: {
    ground: "#F2B07B",
    draw: () => (
      <>
        <path
          d="M200 10Q228 10 228 40Q228 58 208 74H192Q172 58 172 40Q172 10 200 10Z"
          fill="#D94F3D"
        />
        <path
          d="M200 10Q212 10 212 40Q212 58 204 74H196Q188 58 188 40Q188 10 200 10Z"
          fill="#F2D16B"
        />
        <path d="M193 74L195 84M207 74L205 84" stroke="#6B4A2B" strokeWidth="1.5" />
        <rect x="193" y="84" width="14" height="10" rx="2" fill="#6B4A2B" />
      </>
    ),
  },
  canal: {
    ground: "#6FA8C7",
    draw: () => (
      <>
        <path d="M156 70Q200 86 244 70L236 80Q200 92 164 80Z" fill="#382821" />
        <path d="M244 70L252 56" stroke="#382821" strokeWidth="3" />
        <path d="M160 74L152 62" stroke="#382821" strokeWidth="3" />
        <path d="M212 76L232 30" stroke="#6B4A2B" strokeWidth="2.5" />
        <path d="M186 66V56H204V66Z" fill="#E8C979" />
      </>
    ),
  },
  ski: {
    ground: "#9CC3E4",
    draw: () => (
      <>
        <path d="M120 100L176 30L204 62L224 44L284 100Z" fill="#FFFFFF" />
        <path d="M176 30L204 62L188 100H164L182 64Z" fill="#E3EDF6" />
        <path d="M150 16L262 40" stroke="#3A4E66" strokeWidth="1.5" />
        {[170, 206, 242].map((x) => (
          <g key={x} transform={`translate(${x} ${22 + (x - 150) * 0.21})`}>
            <path d="M0 0V8" stroke="#3A4E66" strokeWidth="1.5" />
            <rect x="-6" y="8" width="12" height="7" rx="2" fill="#D9473D" />
          </g>
        ))}
        <g stroke="#D9473D" strokeWidth="4" strokeLinecap="round">
          <path d="M208 92L246 70" />
          <path d="M216 96L254 74" />
        </g>
      </>
    ),
  },
  beach: {
    ground: "#F4D9A6",
    draw: () => (
      <>
        <path d="M0 70Q100 62 200 70T400 70V130H0Z" fill="#4BA3C7" />
        <path d="M200 26V92" stroke="#7A5A3A" strokeWidth="3" />
        <path d="M164 40Q200 4 236 40Z" fill="#E4583E" />
        <path d="M176 40Q200 10 200 40M224 40Q200 10 200 40" fill="#F6F1E4" />
        <circle cx="262" cy="24" r="12" fill="#FCE49A" />
      </>
    ),
  },
  grapes: {
    ground: "#8E5B86",
    draw: () => (
      <>
        <path d="M200 14Q204 22 200 28" stroke="#5B4632" strokeWidth="3" fill="none" />
        {leaf(202, 22, 26, -20, "#382821")}
        <g fill="#E2C3DE">
          {[
            [188, 34],
            [200, 34],
            [212, 34],
            [194, 45],
            [206, 45],
            [182, 45],
            [218, 45],
            [188, 56],
            [200, 56],
            [212, 56],
            [194, 67],
            [206, 67],
            [200, 78],
          ].map(([cx, cy]) => (
            <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r="6.5" />
          ))}
        </g>
      </>
    ),
  },
} satisfies Record<CoverName, Art>;

export type ArtName = CoverName;

/** Anywhere without art of its own: the sun over two hills, on a ground of its own. */
export function horizon(ground: string, hill: string): Art {
  return {
    ground,
    draw: () => (
      <>
        <circle cx="214" cy="40" r="20" fill="#FBE7B5" />
        <path d="M120 100Q170 48 222 86Q252 66 290 100Z" fill={hill} />
      </>
    ),
  };
}
