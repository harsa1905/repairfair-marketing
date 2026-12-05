/* RepairFair showcase: quote toggle and tick-box reveal */
(function () {
  "use strict";

  function formatAud(amount) {
    return "$" + amount.toLocaleString("en-AU");
  }

  function initQuotes() {
    var panels = document.querySelectorAll("[data-quote]");
    panels.forEach(function (panel) {
      var totalEl = panel.querySelector("[data-quote-total]");
      var countEl = panel.querySelector("[data-quote-count]");
      var buttons = panel.querySelectorAll(".quote-btn[data-amt]");
      if (!totalEl || !buttons.length) return;

      function update() {
        var sum = 0;
        var approved = 0;
        buttons.forEach(function (btn) {
          var isOn = btn.getAttribute("aria-pressed") === "true";
          btn.textContent = isOn ? "Approved" : "Approve";
          if (isOn) {
            sum += Number(btn.getAttribute("data-amt")) || 0;
            approved += 1;
          }
        });
        totalEl.textContent = formatAud(sum);
        if (countEl) {
          countEl.textContent = approved + " of " + buttons.length + " lines approved";
        }
      }

      panel.addEventListener("click", function (ev) {
        var btn = ev.target.closest(".quote-btn[data-amt]");
        if (!btn || !panel.contains(btn)) return;
        var next = btn.getAttribute("aria-pressed") !== "true";
        btn.setAttribute("aria-pressed", String(next));
        update();
      });

      update();
    });
  }

  function initTickMotion() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (!("IntersectionObserver" in window)) return;

    var tables = document.querySelectorAll("[data-tick-animate]");
    tables.forEach(function (table) {
      var boxes = Array.prototype.slice.call(table.querySelectorAll(".box.on"));
      if (!boxes.length) return;

      boxes.forEach(function (box) {
        box.classList.add("tick-pending");
      });

      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            observer.unobserve(table);
            boxes.forEach(function (box, idx) {
              window.setTimeout(function () {
                box.classList.remove("tick-pending");
              }, idx * 60);
            });
          });
        },
        { threshold: 0.15 }
      );

      observer.observe(table);
    });
  }

  function initCalculator() {
    var forms = document.querySelectorAll("[data-calc]");
    forms.forEach(function (form) {
      var priceInputs = form.querySelectorAll('input[name="calc-price"]');
      var quotesInput = form.querySelector('[data-calc-input="quotes"]');
      var phoneInput = form.querySelector('[data-calc-input="phone"]');
      var waInput = form.querySelector('[data-calc-input="wa"]');

      var quotesVal = form.querySelector('[data-calc-readout="quotes"]');
      var phoneVal = form.querySelector('[data-calc-readout="phone"]');
      var waVal = form.querySelector('[data-calc-readout="wa"]');

      var outCost = form.querySelector('[data-calc-out="cost"]');
      var outMargin = form.querySelector('[data-calc-out="margin"]');
      var outPayback = form.querySelector('[data-calc-out="payback"]');
      var outPaybackCash = form.querySelector('[data-calc-out="payback-cash"]');

      if (!quotesInput || !phoneInput || !waInput || !outCost) return;

      function fmtMoney(n) {
        var abs = Math.abs(n).toFixed(2);
        return (n < 0 ? "-$" : "$") + abs;
      }

      function fmtMonths(n) {
        if (!isFinite(n) || n <= 0) return "No payback";
        return n.toFixed(1) + " months";
      }

      function compute() {
        var price = 49;
        priceInputs.forEach(function (r) {
          if (r.checked) price = Number(r.value);
        });
        var quotes = Number(quotesInput.value);
        var phonePct = Number(phoneInput.value);
        var waPct = Number(waInput.value);
        var phone = phonePct / 100;
        var wa = waPct / 100;

        if (quotesVal) quotesVal.textContent = String(quotes);
        if (phoneVal) phoneVal.textContent = phonePct + "%";
        if (waVal) waVal.textContent = waPct + "%";

        var autoCost = wa * 0.0148 + (1 - wa) * 0.10;
        var autoPerQuote = (1 - phone) + 1;
        var costPerQuote = autoPerQuote * autoCost + 0.7 * 0.05 + 0.005;
        var costPerReport = (1 - phone) * autoCost + 0.005;
        var costToServe = quotes * costPerQuote + 20 * costPerReport;
        var autoMsgs = quotes * autoPerQuote + 20 * (1 - phone);
        var overage = Math.max(0, autoMsgs - 100) * 0.10;
        var fees = (price + overage) * 0.0175 + 0.30;
        var margin = price + overage - costToServe - fees;
        var costToWin = (5775 + 90 + 10 * 3 * costToServe) / 5;
        var cashToWin = (90 + 10 * 3 * costToServe) / 5;
        var payback = margin > 0 ? costToWin / margin : Infinity;
        var paybackCash = margin > 0 ? cashToWin / margin : Infinity;

        outCost.textContent = fmtMoney(costToServe);
        outMargin.textContent = fmtMoney(margin);
        outMargin.classList.toggle("is-warn", margin <= 0);
        outPayback.textContent = fmtMonths(payback);
        outPayback.classList.toggle("is-warn", !isFinite(payback));
        outPaybackCash.textContent = fmtMonths(paybackCash);
        outPaybackCash.classList.toggle("is-warn", !isFinite(paybackCash));
      }

      form.addEventListener("input", compute);
      form.addEventListener("change", compute);
      compute();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      initQuotes();
      initTickMotion();
      initCalculator();
    });
  } else {
    initQuotes();
    initTickMotion();
    initCalculator();
  }
})();
