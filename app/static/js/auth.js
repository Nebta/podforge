/**
 * PodForge — MSAL.js Authentication
 */

let msalInstance = null;
let currentAccount = null;

/**
 * Initialize MSAL and check for existing sessions.
 */
async function initAuth() {
    // Fetch config from server (in case template vars aren't available)
    let config = APP_CONFIG;
    
    // In dev mode, skip auth
    if (!config.clientId || config.clientId === "") {
        showApp({ name: "Developer", username: "dev@localhost" });
        return;
    }

    const msalConfig = {
        auth: {
            clientId: config.clientId,
            authority: `https://login.microsoftonline.com/${config.tenantId}`,
            redirectUri: config.appUrl + "/",
            postLogoutRedirectUri: config.appUrl + "/",
        },
        cache: {
            cacheLocation: "sessionStorage",
            storeAuthStateInCookie: false,
        },
    };

    msalInstance = new msal.PublicClientApplication(msalConfig);

    // Handle redirect response
    try {
        const response = await msalInstance.handleRedirectPromise();
        if (response) {
            currentAccount = response.account;
            showApp({
                name: currentAccount.name,
                username: currentAccount.username,
            });
            return;
        }
    } catch (error) {
        console.error("Redirect error:", error);
    }

    // Check for existing session
    const accounts = msalInstance.getAllAccounts();
    if (accounts.length > 0) {
        currentAccount = accounts[0];
        showApp({
            name: currentAccount.name,
            username: currentAccount.username,
        });
    } else {
        showLogin();
    }
}

/**
 * Sign in with Microsoft.
 */
async function signIn() {
    if (!msalInstance) {
        showApp({ name: "Developer", username: "dev@localhost" });
        return;
    }

    try {
        await msalInstance.loginRedirect({
            scopes: [`api://${APP_CONFIG.clientId}/access_as_user`],
        });
    } catch (error) {
        console.error("Login error:", error);
        // Fallback to popup
        try {
            const response = await msalInstance.loginPopup({
                scopes: [`api://${APP_CONFIG.clientId}/access_as_user`],
            });
            currentAccount = response.account;
            showApp({
                name: currentAccount.name,
                username: currentAccount.username,
            });
        } catch (popupError) {
            console.error("Popup login error:", popupError);
        }
    }
}

/**
 * Sign out.
 */
function signOut() {
    if (msalInstance) {
        msalInstance.logoutRedirect();
    }
}

/**
 * Get an access token for API calls.
 */
async function getAccessToken() {
    if (!msalInstance || !currentAccount) {
        return null; // Dev mode
    }

    const tokenRequest = {
        scopes: [`api://${APP_CONFIG.clientId}/access_as_user`],
        account: currentAccount,
    };

    try {
        const response = await msalInstance.acquireTokenSilent(tokenRequest);
        return response.accessToken;
    } catch (error) {
        // Token expired, try interactive
        try {
            const response = await msalInstance.acquireTokenPopup(tokenRequest);
            return response.accessToken;
        } catch (interactiveError) {
            console.error("Token acquisition error:", interactiveError);
            signOut();
            return null;
        }
    }
}

/**
 * Make an authenticated API call.
 */
async function apiCall(url, options = {}) {
    const token = await getAccessToken();
    
    const headers = {
        "Content-Type": "application/json",
        ...options.headers,
    };

    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    return fetch(url, { ...options, headers });
}

// --- UI Helpers ---

function showLogin() {
    document.getElementById("auth-banner").classList.remove("hidden");
    document.getElementById("app").classList.add("hidden");
}

function showApp(user) {
    document.getElementById("auth-banner").classList.add("hidden");
    document.getElementById("app").classList.remove("hidden");
    document.getElementById("user-name").textContent = user.name || user.username;
    if (typeof loadLibrary === "function") loadLibrary();
}

// Initialize on page load
document.addEventListener("DOMContentLoaded", initAuth);
