// The page an unpaired phone sees: enter the code from the laptop, then load Dayroll.
const form = document.getElementById("pair-form");
const error = document.getElementById("pair-error");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  error.textContent = "";
  try {
    const response = await fetch("/api/phone/pair", {
      method: "POST",
      headers: { "X-Dayroll": "1", "Content-Type": "application/json" },
      body: JSON.stringify({ code: form.code.value }),
    });
    if (response.ok) {
      location.reload();
      return;
    }
    const data = await response.json().catch(() => ({}));
    error.textContent = typeof data.detail === "string" ? data.detail : "Something went wrong. Try again.";
  } catch {
    error.textContent = "Can't reach the laptop. Are you on the same Wi-Fi?";
  }
});
