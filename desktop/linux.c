// Use the distribution's WebKit process and GTK libraries outside PyInstaller.
#include <webkit2/webkit2.h>
#include <string.h>
#include <stdio.h>

static int status = 0;
static gboolean timeout(gpointer unused) {
    gtk_main_quit();
    return G_SOURCE_REMOVE;
}

static void checked(GObject *view, GAsyncResult *result, gpointer unused) {
    JSCValue *value = webkit_web_view_evaluate_javascript_finish(WEBKIT_WEB_VIEW(view), result, NULL);
    if (value && jsc_value_to_boolean(value)) {
        status = 0;
        gtk_main_quit();
    }
    if (value) g_object_unref(value);
}

static gboolean probe(gpointer view) {
    webkit_web_view_evaluate_javascript(view,
        "document.body.innerText.includes('Set up Tempo')", -1, NULL, NULL, NULL, checked, NULL);
    return G_SOURCE_CONTINUE;
}

static gboolean external(WebKitWebView *view, WebKitPolicyDecision *decision,
                         WebKitPolicyDecisionType type, gpointer unused) {
    if (type != WEBKIT_POLICY_DECISION_TYPE_NEW_WINDOW_ACTION) return FALSE;
    WebKitNavigationAction *action = webkit_navigation_policy_decision_get_navigation_action(
        WEBKIT_NAVIGATION_POLICY_DECISION(decision));
    const char *uri = webkit_uri_request_get_uri(webkit_navigation_action_get_request(action));
    if (webkit_navigation_action_is_user_gesture(action) && g_str_has_prefix(uri, "https://"))
        gtk_show_uri_on_window(NULL, uri, GDK_CURRENT_TIME, NULL);
    webkit_policy_decision_ignore(decision);
    return TRUE;
}

int main(int argc, char **argv) {
    if (argc < 2 || !g_str_has_prefix(argv[1], "http://127.0.0.1:")) return 2;
    gtk_init(&argc, &argv);
    g_set_application_name("Tempo Chess");
    GtkWidget *window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(window), "Tempo");
    gtk_window_set_default_size(GTK_WINDOW(window), 1180, 830);
    gtk_window_set_icon_name(GTK_WINDOW(window), "tempo-chess");
    WebKitWebContext *context = webkit_web_context_new_ephemeral();
    GtkWidget *view = webkit_web_view_new_with_context(context);
    g_object_unref(context);
    gtk_container_add(GTK_CONTAINER(window), view);
    g_signal_connect(window, "destroy", G_CALLBACK(gtk_main_quit), NULL);
    g_signal_connect(view, "decide-policy", G_CALLBACK(external), NULL);
    if (argc == 3 && !strcmp(argv[2], "--test-window")) {
        status = 1;
        g_timeout_add(300, probe, view);
        g_timeout_add_seconds(30, timeout, NULL);
    }
    char token[64];
    if (!fgets(token, sizeof token, stdin)) return 2;
    char *uri = g_strconcat(argv[1], "/#tempo=", token, NULL);
    webkit_web_view_load_uri(WEBKIT_WEB_VIEW(view), uri);
    g_free(uri);
    gtk_widget_show_all(window);
    gtk_main();
    return status;
}
