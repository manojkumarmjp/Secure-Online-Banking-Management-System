(function () {
    function enhanceReveal() {
        requestAnimationFrame(function () {
            document.querySelectorAll(".reveal").forEach(function (el) {
                el.classList.add("is-visible");
            });
        });
    }

    const root = document.getElementById("react-root");
    if (!root || !window.React || !window.ReactDOM) {
        enhanceReveal();
        return;
    }

    const e = React.createElement;

    function Brand() {
        return e("a", { className: "brand", href: "/" },
            e("span", { className: "brand-mark" }, "PB"),
            e("span", null, "ProBank")
        );
    }

    function Topbar(props) {
        return e("header", { className: "topbar" },
            e(Brand),
            e("nav", { className: "nav-actions" }, props.children)
        );
    }

    function Home() {
        return e("div", { className: "app-shell" },
            e(Topbar, null,
                e("a", { className: "btn secondary", href: "/login" }, "Login"),
                e("a", { className: "btn", href: "/register" }, "Open Account")
            ),
            e("main", { className: "hero" },
                e("section", { className: "hero-copy reveal" },
                    e("h1", null, "Colorful digital banking for ", e("span", { className: "accent-text" }, "everyday money")),
                    e("p", null, "Track balances, move funds, review transactions, and apply for loans from one bright, responsive banking workspace."),
                    e("div", { className: "hero-actions" },
                        e("a", { className: "btn", href: "/register" }, "Get Started"),
                        e("a", { className: "btn secondary", href: "/login" }, "I already have an account")
                    )
                ),
                e("aside", { className: "hero-panel balance-visual reveal" },
                    e("div", { className: "card-chip" }),
                    e("div", { className: "card-number" }, "4582  8801  2468"),
                    e("p", null, "Smart account dashboard"),
                    e("div", { className: "mini-stat-row" },
                        e("div", { className: "mini-stat" }, "Savings", e("b", null, "+18%")),
                        e("div", { className: "mini-stat" }, "Security", e("b", null, "OTP")),
                        e("div", { className: "mini-stat" }, "Loans", e("b", null, "Fast"))
                    )
                )
            )
        );
    }

    function AuthPage(props) {
        return e("div", { className: "app-shell" },
            e(Topbar, null,
                e("a", { className: "btn secondary", href: "/" }, "Home"),
                e("a", { className: "btn", href: props.switchHref }, props.switchText)
            ),
            e("main", { className: "auth-wrap" },
                e("div", { className: "auth-layout" },
                    e("section", { className: "card auth-card reveal" },
                        e("span", { className: "badge" }, props.label),
                        e("h1", null, props.title),
                        e("p", { className: "section-subtitle" }, props.subtitle),
                        props.message ? e("p", { className: "notice success" }, props.message) : null,
                        props.error ? e("p", { className: "notice error" }, props.error) : null,
                        props.children
                    ),
                    e("section", { className: "card auth-side reveal" },
                        e("span", { className: "badge" }, props.sideLabel),
                        e("h2", null, props.sideTitle),
                        e("p", { className: "section-subtitle" }, props.sideText),
                        e("a", { className: "btn secondary", href: props.switchHref }, props.switchText)
                    )
                )
            )
        );
    }

    function mountHome(target) {
        ReactDOM.createRoot(target).render(e(Home));
    }

    function mountLogin(target) {
        ReactDOM.createRoot(target).render(e(AuthPage, {
            label: "Login Section",
            title: "Welcome back",
            subtitle: "Enter your phone number. We will send an OTP to verify your login.",
            sideLabel: "Register Section",
            sideTitle: "New to ProBank?",
            sideText: "Create an account first, then use phone OTP login to access your dashboard.",
            switchHref: "/register",
            switchText: "Create Account",
            message: target.dataset.message || "",
            error: target.dataset.error || ""
        }, e("form", { method: "POST" },
            e("input", { type: "tel", name: "phone", placeholder: "Phone Number", required: true }),
            e("br"),
            e("br"),
            e("button", { className: "btn", type: "submit" }, "Send OTP")
        )));
    }

    function mountRegister(target) {
        ReactDOM.createRoot(target).render(e(AuthPage, {
            label: "Register Section",
            title: "Create your account",
            subtitle: "Start with a fresh account and a bright new money dashboard.",
            sideLabel: "Login Section",
            sideTitle: "Already registered?",
            sideText: "Go to the login section and use your phone number with the project OTP.",
            switchHref: "/login",
            switchText: "Login",
            message: target.dataset.message || "",
            error: target.dataset.error || ""
        }, e("form", { method: "POST" },
            e("input", { type: "text", name: "name", placeholder: "Full Name", required: true }),
            e("input", { type: "email", name: "email", placeholder: "Email", required: true }),
            e("input", { type: "tel", name: "phone", placeholder: "Phone Number", required: true }),
            e("input", { type: "password", name: "password", placeholder: "Password", required: true }),
            e("br"),
            e("br"),
            e("button", { className: "btn", type: "submit" }, "Register")
        )));
    }

    function mountOtp(target) {
        const phone = target.dataset.phone || "your phone";
        const otp = target.dataset.otp || "";
        ReactDOM.createRoot(target).render(e(AuthPage, {
            label: "OTP Section",
            title: "Verify OTP",
            subtitle: "Enter the one-time code sent to " + phone + ".",
            sideLabel: "Login Section",
            sideTitle: "Need a new OTP?",
            sideText: "Return to login and submit your phone number again.",
            switchHref: "/login",
            switchText: "Back to Login",
            error: target.dataset.error || ""
        }, otp ? e("p", { className: "notice success" }, "Project OTP: " + otp) : null,
            e("form", { method: "POST" },
                e("input", { type: "number", name: "otp", placeholder: "Enter OTP", required: true }),
                e("br"),
                e("br"),
                e("button", { className: "btn green", type: "submit" }, "Verify")
            )
        ));
    }

    const page = root.dataset.page;
    if (page === "home") mountHome(root);
    if (page === "login") mountLogin(root);
    if (page === "register") mountRegister(root);
    if (page === "otp") mountOtp(root);

    enhanceReveal();
}());
