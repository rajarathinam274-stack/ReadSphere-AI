const colour = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      // Named for what they do. The values are in src/index.css.
      colors: {
        page: colour("page"),
        panel: colour("panel"),
        sunken: colour("sunken"),
        press: colour("press"),
        line: colour("line"),
        edge: colour("edge"),
        ink: colour("ink"),
        soft: colour("soft"),
        muted: colour("muted"),
        bright: { DEFAULT: colour("bright"), strong: colour("bright-strong") },
        action: { DEFAULT: colour("action"), strong: colour("action-strong") },
        link: colour("action"),
        good: { DEFAULT: colour("good"), wash: colour("good-wash"), line: colour("good-line") },
        warn: { DEFAULT: colour("warn"), wash: colour("warn-wash"), line: colour("warn-line") },
        bad: { DEFAULT: colour("bad"), strong: colour("bad-strong"), wash: colour("bad-wash"), line: colour("bad-line") },
        marker: {
          amber: colour("marker-amber"),
          emerald: colour("marker-emerald"),
          sky: colour("marker-sky"),
          rose: colour("marker-rose")
        }
      },
      fontFamily: { book: ["Literata", "Georgia", "serif"] }
    }
  },
  plugins: []
};
