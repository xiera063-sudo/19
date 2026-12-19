(function () {
  function formatTWD(value) {
    return "NT$" + Number(value || 0).toLocaleString("zh-TW");
  }

  function formatHours(value) {
    const num = Number(value || 0);
    return (Number.isInteger(num) ? num : num.toFixed(1)) + " 小時";
  }

  function initEstimator(root) {
    const mode = root.dataset.mode || "pricing"; // "pricing" | "booking"
    const summaryBox = document.getElementById("estimate-summary");
    if (!summaryBox) return;

    const elPlan = document.getElementById("sum-plan");
    const elSize = document.getElementById("sum-size");
    const elBase = document.getElementById("sum-base");
    const elSizeExtra = document.getElementById("sum-size-extra");
    const elAddons = document.getElementById("sum-addons");
    const elTravel = document.getElementById("sum-travel");
    const elTotal = document.getElementById("sum-total");
    const elHours = document.getElementById("sum-hours");
    const elError = document.getElementById("sum-error");
    const ctaLink = document.getElementById("sum-booking-link");
    const areaSelect = root.querySelector("select[name='area_id']");

    function readSelection() {
      const planInput = root.querySelector("input[name='plan_id']:checked");
      const sizeInput = root.querySelector("input[name='size_tier_id']:checked");
      const addonInputs = Array.from(root.querySelectorAll("input[name='addon_ids']:checked"));
      const areaId = areaSelect && areaSelect.value ? Number(areaSelect.value) : null;

      return {
        plan_id: planInput ? Number(planInput.value) : 0,
        size_tier_id: sizeInput ? Number(sizeInput.value) : 0,
        addon_ids: addonInputs.map((i) => Number(i.value)),
        area_id: areaId,
      };
    }

    function updateBookingLink(selection) {
      if (!ctaLink || mode !== "pricing") return;
      const params = new URLSearchParams();
      if (selection.plan_id) params.set("plan_id", String(selection.plan_id));
      if (selection.size_tier_id) params.set("size_tier_id", String(selection.size_tier_id));
      if (selection.area_id) params.set("area_id", String(selection.area_id));
      selection.addon_ids.forEach((id) => params.append("addon_ids", String(id)));
      ctaLink.href = "/booking?" + params.toString();
    }

    let requestSeq = 0;
    async function refreshEstimate() {
      const selection = readSelection();
      updateBookingLink(selection);

      if (!selection.plan_id || !selection.size_tier_id) return;
      const seq = ++requestSeq;

      try {
        const res = await fetch("/api/estimate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(selection),
        });
        const data = await res.json();
        if (seq !== requestSeq) return;

        if (!res.ok) {
          if (elError) {
            elError.textContent = data.error || "無法計算估價，請確認所選項目。";
            elError.hidden = false;
          }
          return;
        }

        if (elError) {
          elError.hidden = true;
          elError.textContent = "";
        }

        const est = data.estimate;
        if (elPlan) elPlan.textContent = est.plan.name;
        if (elSize) elSize.textContent = est.size_tier.label;
        if (elBase) elBase.textContent = formatTWD(est.base_price);
        if (elSizeExtra) elSizeExtra.textContent = formatTWD(est.size_extra_price);
        if (elAddons) {
          elAddons.textContent =
            est.addons.length > 0
              ? `${formatTWD(est.addons_total)}（${est.addons.length} 項）`
              : "NT$0";
        }
        if (elTravel) {
          if (!est.area) {
            elTravel.textContent = "尚未選擇地區";
          } else if (est.travel_fee === 0) {
            elTravel.textContent = `${est.area.district}（免車馬費）`;
          } else {
            elTravel.textContent = `${est.area.district} +${formatTWD(est.travel_fee)}`;
          }
        }
        if (elTotal) elTotal.textContent = formatTWD(est.estimated_price);
        if (elHours) elHours.textContent = "預估工時約 " + formatHours(est.estimated_hours);
      } catch (_err) {
        if (elError) {
          elError.textContent = "估價連線暫時不穩定，送出預約時系統仍會為您精確計算。";
          elError.hidden = false;
        }
      }
    }

    root.addEventListener("change", function (event) {
      if (
        event.target.matches("input[name='plan_id'], input[name='size_tier_id'], input[name='addon_ids'], select[name='area_id']")
      ) {
        refreshEstimate();
      }
    });

    refreshEstimate();
  }

  document.addEventListener("DOMContentLoaded", function () {
    const header = document.querySelector(".site-header");
    const toggle = document.querySelector(".menu-toggle");
    if (header && toggle) {
      toggle.addEventListener("click", function () {
        const isOpen = header.classList.toggle("nav-open");
        toggle.setAttribute("aria-expanded", String(isOpen));
      });
    }

    document.querySelectorAll("[data-estimator]").forEach(initEstimator);

    document.querySelectorAll("[data-copy-text]").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        const text = btn.getAttribute("data-copy-text") || "";
        try {
          await navigator.clipboard.writeText(text);
          const original = btn.textContent;
          btn.textContent = "已複製！";
          setTimeout(() => (btn.textContent = original), 1600);
        } catch (_err) {
          btn.textContent = "請手動選取複製";
        }
      });
    });
  });
})();
