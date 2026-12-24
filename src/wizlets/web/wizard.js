// The little wizard every phone turns into, on its own screen and on the dashboard.
// Set data-mood on the svg to asleep, awake, busy, happy or gone.
// Its hat takes the colour of the --colour variable.
const STAR = "M0-9Q1.5-1.5 9 0Q1.5 1.5 0 9Q-1.5 1.5-9 0Q-1.5-1.5 0-9Z";
const WIZARD = `
<svg class="wizard" viewBox="0 0 120 150" aria-hidden="true" fill="none"
     stroke="#141c44" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round">
  <g class="body">
    <circle cx="60" cy="98" r="37" fill="#fff3d6"/>
    <path class="beard" d="M24 106Q30 122 34 130Q42 146 60 147Q78 146 86 130Q90 122 96 106Q80 118 60 114Q40 118 24 106Z" fill="#fff"/>
    <g class="eyes open"><path d="M46 84v9M74 84v9"/></g>
    <g class="eyes shut"><path d="M40 88q6 5 12 0M68 88q6 5 12 0"/></g>
    <g class="eyes glad"><path d="M40 91q6-10 12 0M68 91q6-10 12 0"/></g>
    <g class="eyes lost"><path d="M42 84l8 8M50 84l-8 8M70 84l8 8M78 84l-8 8"/></g>
    <path class="mouth smile" d="M53 103q7 6 14 0"/>
    <path class="mouth flat" d="M55 105h10"/>
    <path class="mouth grin" d="M50 101h20q-1 11-10 11T50 101z" fill="#141c44"/>
  </g>
  <g class="hat">
    <path d="M28 64C38 46 46 24 66 8Q80-1 86 13Q88 24 77 22C82 38 87 52 92 64Z" fill="var(--colour)"/>
    <path d="M34 53Q60 62 88 53L92 64H28Z" fill="#141c44"/>
    <path d="${STAR}" transform="translate(64 38) scale(.9)" fill="#fff3d6" stroke="none"/>
    <ellipse cx="60" cy="66" rx="54" ry="9.5" fill="var(--colour)"/>
  </g>
  <g class="sparks" fill="#ffd166" stroke="none">
    <path d="${STAR}" transform="translate(10 100)"/>
    <path d="${STAR}" transform="translate(111 88) scale(.8)"/>
    <path d="${STAR}" transform="translate(103 24) scale(1.1)"/>
  </g>
</svg>`;

function makeWizard(mood, bearded) {
  const holder = document.createElement("template");
  holder.innerHTML = WIZARD.trim();
  const wizard = holder.content.firstChild;
  wizard.dataset.mood = mood;
  wizard.classList.toggle("bearded", bearded);
  return wizard;
}

// Both pages work out the same answer from the name, so your wizard matches the big screen.
function hasBeard(name) {
  return [...name].reduce((sum, letter) => sum + letter.charCodeAt(0), 0) % 3 === 0;
}

function letItSnow(flakes) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const sky = document.createElement("div");
  sky.className = "snow";
  sky.setAttribute("aria-hidden", "true");
  for (let i = 0; i < flakes; i++) {
    const flake = document.createElement("i");
    const seconds = 9 + Math.random() * 12;
    flake.style.left = `${Math.random() * 100}%`;
    flake.style.setProperty("--size", `${3 + Math.random() * 6}px`);
    flake.style.setProperty("--drift", `${Math.random() * 120 - 60}px`);
    flake.style.animationDuration = `${seconds}s`;
    flake.style.animationDelay = `${-Math.random() * seconds}s`;
    sky.append(flake);
  }
  document.body.prepend(sky);
}
