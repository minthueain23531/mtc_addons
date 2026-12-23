/** @odoo-module **/

import { download } from "@web/core/network/download";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { PdfOptionsModal } from "@report_pdf_options/js/PdfOptionsModal";

function printPdf(url, env) {
    let iframe = document.createElement("iframe");
    iframe.style.position = "fixed";
    iframe.style.right = "0";
    iframe.style.bottom = "0";
    iframe.style.width = "0";
    iframe.style.height = "0";
    iframe.style.border = "0"; // invisible
    document.body.appendChild(iframe);

    iframe.onload = function () {
        env.services.ui.unblock();
        iframe.contentWindow.focus();
        iframe.contentWindow.print();
        // clean up iframe after printing
//        setTimeout(() => iframe.remove(), 2000);
    };

    // ensure backend returns inline content
    iframe.src = url + (url.includes("?") ? "&" : "?") + "preview=1";
}

registry
    .category("ir.actions.report handlers")
    .add("py3o_handler", async function (action, options, env) {
        if (action.report_type === "py3o") {
            let removeDialog;
            let default_print_option = await new Promise((resolve) => {
                removeDialog = env.services.dialog.add(
                    PdfOptionsModal,
                    {
                        onSelectOption: (option) => {
                            return resolve(option);
                        },
                    },
                    {
                        onClose: () => {
                            resolve("close");
                        },
                    }
                );
            });
            removeDialog();
            if (default_print_option === "close") return true;

            // Build base URL
            let url = `/report/${action.report_type}/${action.report_name}`;
            const actionContext = action.context || {};
            if (action.data && JSON.stringify(action.data) !== "{}") {
                const action_options = encodeURIComponent(
                    JSON.stringify(action.data)
                );
                const context = encodeURIComponent(
                    JSON.stringify(actionContext)
                );
                url += `?options=${action_options}&context=${context}`;
            } else {
                if (actionContext.active_ids) {
                    url += `/${actionContext.active_ids.join(",")}`;
                }
                if (action.report_type === "py3o") {
                    const context = encodeURIComponent(
                        JSON.stringify(user.context)
                    );
                    url += `?context=${context}`;
                }
            }

            env.services.ui.block();
            try {
                if (default_print_option === "print") {
                    printPdf(url, env);
                } else if (default_print_option === "open") {
                    window.open(
                        url + (url.includes("?") ? "&" : "?") + "preview=1",
                        "_blank"
                    );
                    env.services.ui.unblock();
                } else {
                    await download({
                        url: "/report/download",
                        data: {
                            data: JSON.stringify([url, action.report_type]),
                            context: JSON.stringify(user.context),
                        },
                    });
                }
            } finally {
                env.services.ui.unblock();
            }

            const onClose = options.onClose;
            if (action.close_on_report_download) {
                return env.services.action.doAction(
                    { type: "ir.actions.act_window_close" },
                    { onClose }
                );
            } else if (onClose) {
                onClose();
            }
            return Promise.resolve(true);
        }
        return Promise.resolve(false);
    });
