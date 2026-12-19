// 선택 화면의 동작: 최대 개수 제한, 고른 향 표시, 문장 분석 결과를 선택에 반영
const pickForm = document.getElementById("pick-form");
const picked = document.getElementById("picked");
const goButton = pickForm.querySelector(".go");
const boxes = [...pickForm.querySelectorAll("input[name=scent]")];
const MAX = Number(pickForm.dataset.max);
const talkForm = document.getElementById("talk-form");
const talkResult = document.getElementById("talk-result");

// ---------- 가격 슬라이더 ----------
const track = document.getElementById("track");
const minInput = document.getElementById("min");
const maxInput = document.getElementById("max");
const LIMIT = Number(maxInput.max);
let dragging = null;

function priceText() {
  const low = Number(minInput.value);
  const high = Number(maxInput.value);
  if (low === 0 && high === LIMIT) return "전체 가격";
  if (low === 0) return `${high}만원 이하`;
  if (high === LIMIT) return `${low}만원 이상`;
  return `${low}만~${high}만원`;
}
function drawPrice() {
  document.getElementById("price-text").textContent = priceText();
  const fill = document.getElementById("fill");
  fill.style.left = `${(minInput.value / LIMIT) * 100}%`;
  fill.style.right = `${100 - (maxInput.value / LIMIT) * 100}%`;
  minInput.setAttribute("aria-valuetext", `${minInput.value}만원`);
  maxInput.setAttribute("aria-valuetext", Number(maxInput.value) === LIMIT ? "제한 없음" : `${maxInput.value}만원`);
}
// 두 손잡이가 서로 넘어가지 않게 1만원 간격을 지킨다
function setPrice(input, value) {
  input.value = input === minInput
    ? Math.min(value, Number(maxInput.value) - 1)
    : Math.max(value, Number(minInput.value) + 1);
  drawPrice();
  refresh();
}
function pointerValue(event) {
  const box = track.getBoundingClientRect();
  return Math.round(Math.min(1, Math.max(0, (event.clientX - box.left) / box.width)) * LIMIT);
}
track.addEventListener("pointerdown", (event) => {
  if (event.button !== 0) return;
  event.preventDefault();
  const value = pointerValue(event);
  const toMin = Math.abs(value - minInput.value);
  const toMax = Math.abs(value - maxInput.value);
  // 누른 곳에서 가까운 손잡이를 잡는다
  dragging = toMin < toMax || (toMin === toMax && value < minInput.value) ? minInput : maxInput;
  dragging.focus({ focusVisible: false });
  track.setPointerCapture(event.pointerId);
  setPrice(dragging, value);
});
track.addEventListener("pointermove", (event) => { if (dragging) setPrice(dragging, pointerValue(event)); });
["pointerup", "pointercancel"].forEach((name) => track.addEventListener(name, () => { dragging = null; }));
// 키보드 방향키로도 조절할 수 있다
[minInput, maxInput].forEach((input) => input.addEventListener("input", () => setPrice(input, Number(input.value))));

function refresh() {
  const names = boxes.filter((b) => b.checked).map((b) => b.dataset.name);
  boxes.forEach((b) => { b.disabled = names.length >= MAX && !b.checked; });
  picked.classList.remove("error");
  picked.textContent = names.length
    ? `${names.join(", ")} · ${priceText()}`
    : `향을 ${MAX}개까지 고를 수 있어요`;
}
pickForm.addEventListener("change", refresh);

pickForm.addEventListener("submit", (event) => {
  if (!boxes.some((b) => b.checked)) {
    event.preventDefault();
    picked.classList.add("error");
    picked.textContent = "향을 하나 이상 골라 주세요";
    return;
  }
  goButton.disabled = true;
  goButton.textContent = "쇼핑몰 찾는 중…";
});
// 결과 화면에서 뒤로 왔을 때 버튼과 표시를 되돌린다
window.addEventListener("pageshow", () => {
  goButton.disabled = false;
  goButton.textContent = "향수 검색";
  drawPrice();
  refresh();
});

talkForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = talkForm.querySelector("button");
  button.disabled = true;
  talkResult.textContent = "향을 찾고 있어요…";
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: document.getElementById("talk").value }),
    });
    const data = await response.json();
    if (!response.ok) {
      talkResult.textContent = data.error;
    } else if (data.scents.length === 0) {
      talkResult.textContent = "어떤 향인지 찾지 못했어요. 비, 레몬, 빨래처럼 떠오르는 것을 적어 보세요.";
    } else {
      boxes.forEach((b) => { b.checked = data.scents.includes(b.value); });
      minInput.value = data.min;
      maxInput.value = data.max;
      drawPrice();
      refresh();
      const names = boxes.filter((b) => b.checked).map((b) => b.dataset.name);
      const who = data.mode === "ai" ? "AI 분석" : "키워드 분석";
      talkResult.textContent = `${who}: ${names.join(", ")} 향을 골라 두었어요. 아래 검색 버튼을 눌러 주세요.`;
    }
  } catch {
    talkResult.textContent = "연결에 문제가 있어요. 잠시 후 다시 시도해 주세요.";
  } finally {
    button.disabled = false;
  }
});
