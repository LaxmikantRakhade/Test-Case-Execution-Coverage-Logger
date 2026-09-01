(function () {

    const root = document.documentElement;

    const themeToggle = document.getElementById("themeToggle");
    const settingsToggle =
        document.getElementById("settingsThemeToggle");

    const themeIcon =
        document.getElementById("themeIcon");

    const themeText =
        document.getElementById("themeText");

    const settingsIcon =
        document.getElementById("settingsThemeIcon");

    const settingsText =
        document.getElementById("settingsThemeText");


    function applyTheme(theme) {

        root.setAttribute("data-theme", theme);

        localStorage.setItem("testflow-theme", theme);

        const isDark = theme === "dark";


        if (themeIcon) {

            themeIcon.className =
                isDark
                ? "bi bi-moon-fill"
                : "bi bi-sun-fill";

        }


        if (themeText) {

            themeText.textContent =
                isDark ? "Dark" : "Light";

        }


        if (settingsIcon) {

            settingsIcon.className =
                isDark
                ? "bi bi-moon-fill"
                : "bi bi-sun-fill";

        }


        if (settingsText) {

            settingsText.textContent =
                isDark ? "Dark" : "Light";

        }

    }


    const savedTheme =
        localStorage.getItem("testflow-theme");


    if (savedTheme) {

        applyTheme(savedTheme);

    } else {

        applyTheme("light");

    }


    function toggleTheme() {

        const current =
            root.getAttribute("data-theme") || "light";

        applyTheme(
            current === "dark"
            ? "light"
            : "dark"
        );

    }


    if (themeToggle) {

        themeToggle.addEventListener(
            "click",
            toggleTheme
        );

    }


    if (settingsToggle) {

        settingsToggle.addEventListener(
            "click",
            toggleTheme
        );

    }

})();
