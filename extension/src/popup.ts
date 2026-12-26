import { checkUrl, type Verdict } from "./verdict.ts";

/** `accent` is the end of the title, shown in the colour of the result. */
const messages: Record<Verdict, { title: string; accent: string; advice: string }> = {
  suspicious: {
    title: "",
    accent: "Suspicious",
    advice: "Don’t enter passwords or card details here.",
  },
  careful: {
    title: "Be ",
    accent: "careful",
    advice: "Make sure it’s the site you meant to visit.",
  },
  "no-warning": {
    title: "No warning signs ",
    accent: "found",
    advice: "Nothing in this address stands out. Still check the page before you enter personal details.",
  },
  unsupported: {
    title: "Can’t check ",
    accent: "this page",
    advice: "Only public web pages can be checked, not browser pages, files or your own network.",
  },
};

const element = (id: string) => document.getElementById(id)!;

async function main() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const { verdict, reasons } = checkUrl(tab?.url);
  document.body.dataset.verdict = verdict;
  const accent = document.createElement("span");
  accent.textContent = messages[verdict].accent;
  element("title").replaceChildren(messages[verdict].title, accent);
  element("advice").textContent = messages[verdict].advice;
  element("reasons").replaceChildren(
    ...reasons.map((reason) => {
      const item = document.createElement("li");
      item.textContent = reason;
      return item;
    }),
  );
  element("host").textContent = verdict === "unsupported" ? "" : new URL(tab.url!).hostname;
}

main().catch((error) => {
  console.error(error);
  document.body.dataset.verdict = "unsupported";
  element("title").textContent = "Something went wrong";
  element("advice").textContent = "This page wasn’t checked. Close this window and try again.";
});
