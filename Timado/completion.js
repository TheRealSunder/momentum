const params = new URLSearchParams(location.search);
document.querySelector("h1").textContent =
  params.get("phase") === "focus" ? "Focus session complete" : "Break complete";
document.querySelector("p").textContent = params.get("message");
document.querySelector("button").onclick = () => window.close();
window.addEventListener("keydown", (event) => {
  if (event.key === "Escape") window.close();
});
