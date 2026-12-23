/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { PdfOptionsModal } from "./PdfOptionsModal";
import { rpc } from "@web/core/network/rpc";
//import { jsPDF } from "jspdf";

function getWKHTMLTOPDF_MESSAGES(status) {
    const link = '<br><br><a href="http://wkhtmltopdf.org/" target="_blank">wkhtmltopdf.org</a>'; // FIXME missing markup
    const _status = {
        broken:
            _t(
                "Your installation of Wkhtmltopdf seems to be broken. The report will be shown in html."
            ) + link,
        install:
            _t("Unable to find Wkhtmltopdf on this system. The report will be shown in html.") +
            link,
        upgrade:
            _t(
                "You should upgrade your version of Wkhtmltopdf to at least 0.12.0 in order to get a correct display of headers and footers as well as support for table-breaking between pages."
            ) + link,
        workers: _t(
            "You need to start Odoo with at least two workers to print a pdf version of the reports."
        ),
    };
    return _status[status];
}

let iframeForReport;

function printPdf(url, callback) {
    let iframe = iframeForReport;
    if (!iframe) {
        iframe = iframeForReport = document.createElement('iframe');
        iframe.className = 'pdfIframe'
        document.body.appendChild(iframe);
        iframe.style.display = 'none';
        iframe.onload = function () {
            setTimeout(function () {
                iframe.focus();
                iframe.contentWindow.print();
                URL.revokeObjectURL(url)
                callback();
            }, 1);
        };
    }
    iframe.src = url;
}

function getReportUrl(action, type, env) {
    let url = `/report/${type}/${action.report_name}`;
    const actionContext = action.context || {};
    if (action.data && JSON.stringify(action.data) !== "{}") {
        // build a query string with `action.data` (it's the place where reports
        // using a wizard to customize the output traditionally put their options)
        const options = encodeURIComponent(JSON.stringify(action.data));
        const context = encodeURIComponent(JSON.stringify(actionContext));
        url += `?options=${options}&context=${context}`;
    } else {
        if (actionContext.active_ids) {
            url += `/${actionContext.active_ids.join(",")}`;
        }
        // Use action.context (fallback to empty object) instead of env.services.user.context
        const context = encodeURIComponent(JSON.stringify(actionContext || {}));
        // If URL already has query part (unlikely here), use '&' — but we always add '?context=' for clarity
        url += (url.includes("?") ? "&" : "?") + `context=${context}`;
    }
    return url;
}

/**
 * Opens a new tab and triggers browser print
 */
//function printHtml(url) {
//    const win = window.open(url, "_blank");
//    if (win) {
//        const timer = setInterval(() => {
//            if (win.document.readyState === "complete") {
//                clearInterval(timer);
//                setTimeout(() => {
//                    win.focus();
//                    win.print();
//                }, 300);
//            }
//        }, 500);
//    }
//}
function printHtml(url, env, callback) {
    alert("💡 Tip: To see background colors, please enable 'Background graphics' in your print dialog settings.");
    let iframe = document.getElementById("htmlReportIframe");
    if (!iframe) {
        iframe = document.createElement("iframe");
        iframe.id = "htmlReportIframe";
        iframe.style.display = "none";
        document.body.appendChild(iframe);
    }

    // Block UI (Odoo style)
    env.services.ui.block();

    iframe.onload = function () {
        setTimeout(() => {
            try {
                iframe.contentWindow.focus();
                iframe.contentWindow.print();
            } finally {
                env.services.ui.unblock();
                if (callback) callback();
            }
        }, 200);
    };

    iframe.src = url;
}

/**
 * Convert HTML report to PDF and auto-download (no print preview)
 */
function printHiddenHtml(url, callback) {
    const iframe = document.createElement("iframe");
    iframe.style.position = "fixed";
    iframe.style.width = "0";
    iframe.style.height = "0";
    iframe.style.border = "none";
    iframe.src = url;
    document.body.appendChild(iframe);

    iframe.onload = function () {
        const win = iframe.contentWindow;
        if (!win) return;
        setTimeout(() => {
            win.focus();
            win.print(); // opens Save as PDF dialog
            setTimeout(() => {
                document.body.removeChild(iframe);
                if (callback) callback();
            }, 2000);
        }, 800);
    };
}



let wkhtmltopdfStateProm;

registry
    .category("ir.actions.report handlers")
    .add("html_report_options_handler", async function (action, options, env) {
        let { default_print_option, report_type } = action;
        if (report_type !== "qweb-html" || default_print_option === "download")
            return false;
        if (!default_print_option) {
            let removeDialog;
            default_print_option = await new Promise(resolve => {
                removeDialog = env.services.dialog.add(
                    PdfOptionsModal,
                    {
                        onSelectOption: (option) => {
                            return resolve(option);
                        }
                    },
                    {
                        onClose: () => {
                            resolve("close");
                        }
                    }
                );
            });
            removeDialog();
            if (default_print_option === "close")
                return true;
            if (default_print_option === "open")
                return false;
        }
        const url = getReportUrl(action, "html", env);
        if (default_print_option === "print") {
            printHtml(url, env);
            return true;
        }

        if (default_print_option === "download") {
            env.services.ui.block();
            printHiddenHtml(url, () => {
                env.services.ui.unblock();
            });
            return true;
        }
    })

//registry
//    .category("ir.actions.report handlers")
//    .add("pdf_report_options_handler", async function (action, options, env) {
//        let { default_print_option, report_type } = action;
//        if (report_type !== "qweb-pdf" || default_print_option === "download")
//            return false;
//        if (!default_print_option) {
//            let removeDialog;
//            default_print_option = await new Promise(resolve => {
//                removeDialog = env.services.dialog.add(
//                    PdfOptionsModal,
//                    {
//                        onSelectOption: (option) => {
//                            return resolve(option);
//                        }
//                    },
//                    {
//                        onClose: () => {
//                            resolve("close");
//                        }
//                    }
//                );
//            });
//            removeDialog();
//            if (default_print_option === "close")
//                return true;
//            if (default_print_option === "download")
//                return false;
//        }
//
//        // check the state of wkhtmltopdf before proceeding
//        if (!wkhtmltopdfStateProm) {
//            wkhtmltopdfStateProm = await rpc("/report/check_wkhtmltopdf");
//        }
//        const state = wkhtmltopdfStateProm;
//        // display a notification according to wkhtmltopdf's state
//        const message = getWKHTMLTOPDF_MESSAGES(state)
//        if (message) {
//            env.services.notification.add(message, {
//                sticky: true,
//                title: _t("Report"),
//            });
//        }
//        if (["upgrade", "ok"].includes(state)) {
//            // trigger the download of the PDF report
//            //return _triggerDownload(action, options, "pdf");
//            const url = getReportUrl(action, "pdf");
//            if (default_print_option === "print") {
//                env.services.ui.block();
//                printPdf(url, () => {
//                    env.services.ui.unblock();
//                });
//            }
//            if (default_print_option === "open") {
//                window.open(url);
//            }
//            return true;
//        } else {
//            // open the report in the client action if generating the PDF is not possible
//            return _executeReportClientAction(action, options);
//        }
//    })
