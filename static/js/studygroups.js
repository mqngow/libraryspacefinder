/*
 * Source / AI Citation
 * Description: Shared tab switching and modal dialog controls for study group list and detail pages
 * AI Use: Deduplicated and extracted with Google Antigravity (Gemini) on 2026-12-07.
 *   Prompt: "Combine the duplicated inline tab and modal JavaScript from group_list.html and group_detail.html into static/js/studygroups.js."
 */

(function () {
    var tabButtons = document.querySelectorAll(".tab-btn[data-tab]");
    var tabPanels = document.querySelectorAll(".tab-panel");
    var tabInput = document.getElementById("filter-tab-input");

    tabButtons.forEach(function (btn) {
        btn.addEventListener("click", function () {
            var target = btn.getAttribute("data-tab");
            tabButtons.forEach(function (other) {
                var isMatch = other === btn;
                other.classList.toggle("active", isMatch);
                other.setAttribute("aria-selected", isMatch ? "true" : "false");
            });
            tabPanels.forEach(function (panel) {
                panel.classList.toggle("active", panel.id === "tab-" + target);
            });
            if (tabInput) {
                tabInput.value = target;
                if (window.history && window.history.replaceState) {
                    var url = new URL(window.location.href);
                    url.searchParams.set("tab", target);
                    window.history.replaceState(null, "", url.toString());
                }
            }
        });
    });

    document.querySelectorAll("[data-open-modal]").forEach(function (trigger) {
        trigger.addEventListener("click", function () {
            var modal = document.getElementById(trigger.getAttribute("data-open-modal"));
            if (modal) {
                modal.classList.add("open");
            }
        });
    });

    function closeAllModals() {
        document.querySelectorAll(".modal-backdrop.open").forEach(function (modal) {
            modal.classList.remove("open");
        });
    }

    document.querySelectorAll("[data-close-modal]").forEach(function (btn) {
        btn.addEventListener("click", closeAllModals);
    });

    document.querySelectorAll(".modal-backdrop").forEach(function (backdrop) {
        backdrop.addEventListener("click", function (event) {
            if (event.target === backdrop) {
                backdrop.classList.remove("open");
            }
        });
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            closeAllModals();
        }
    });
})();
