// ============================================
// DarkLens Background Service Worker
// ============================================

console.log("DarkLens background service worker loaded.");


// ============================================
// Extension Installed / Updated
// ============================================

chrome.runtime.onInstalled.addListener(() => {

    console.log(
        "DarkLens extension installed/updated."
    );

});


// ============================================
// Extension Startup
// ============================================

chrome.runtime.onStartup.addListener(() => {

    console.log(
        "DarkLens service worker started."
    );

});


// ============================================
// Message Handler
// ============================================

chrome.runtime.onMessage.addListener(
    (message, sender, sendResponse) => {

        console.log(
            "DarkLens background message:",
            message
        );


        // ----------------------------------------
        // CHECK BACKEND
        // ----------------------------------------

        if (
            message.action ===
            "CHECK_BACKEND"
        ) {

            fetch(
                "http://127.0.0.1:8000/health"
            )
                .then(response => {

                    if (!response.ok) {

                        throw new Error(
                            "Backend unavailable"
                        );
                    }

                    return response.json();
                })

                .then(data => {

                    sendResponse({

                        success: true,

                        data: data
                    });

                })

                .catch(error => {

                    console.error(
                        "DarkLens backend check failed:",
                        error
                    );


                    sendResponse({

                        success: false,

                        error:
                            "Backend Offline"
                    });

                });


            return true;
        }


        // ----------------------------------------
        // SAVE SCAN
        // ----------------------------------------

        if (
            message.action ===
            "SAVE_SCAN"
        ) {

            saveScan(
                message.scan
            )
                .then(() => {

                    sendResponse({

                        success: true
                    });

                })
                .catch(error => {

                    console.error(
                        "Could not save scan:",
                        error
                    );


                    sendResponse({

                        success: false,

                        error:
                            error.message
                    });

                });


            return true;
        }


        // ----------------------------------------
        // GET SCAN HISTORY
        // ----------------------------------------

        if (
            message.action ===
            "GET_SCAN_HISTORY"
        ) {

            chrome.storage.local.get(
                {
                    scanHistory: []
                },
                result => {

                    sendResponse({

                        success: true,

                        history:
                            result.scanHistory
                    });

                }
            );


            return true;
        }


        // ----------------------------------------
        // CLEAR SCAN HISTORY
        // ----------------------------------------

        if (
            message.action ===
            "CLEAR_SCAN_HISTORY"
        ) {

            chrome.storage.local.remove(
                "scanHistory",
                () => {

                    sendResponse({

                        success: true
                    });

                }
            );


            return true;
        }


        // ----------------------------------------
        // UNKNOWN MESSAGE
        // ----------------------------------------

        sendResponse({

            success: false,

            error:
                "Unknown background action."
        });


        return true;
    }
);


// ============================================
// Save Scan
// ============================================

async function saveScan(
    scan
) {

    if (!scan) {

        throw new Error(
            "No scan data provided."
        );
    }


    const result =
        await chrome.storage.local.get({
            scanHistory: []
        });


    const history =
        Array.isArray(
            result.scanHistory
        )
            ? result.scanHistory
            : [];


    history.unshift(
        scan
    );


    /*
     * Keep only the latest 50 scans.
     */

    const limitedHistory =
        history.slice(
            0,
            50
        );


    await chrome.storage.local.set({

        scanHistory:
            limitedHistory
    });


    console.log(
        "DarkLens: Scan saved."
    );
}