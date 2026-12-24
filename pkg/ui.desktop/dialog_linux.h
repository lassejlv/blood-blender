/* SPDX-License-Identifier: GPL-3.0-or-later
 * GTK owns the native dialogs and its event loop. Resolve its C ABI at runtime so
 * neither a headless build nor the CLI requires GTK development files. */
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>

static _Thread_local char *desktop_path;
static _Thread_local uint64_t desktop_token;

static char *dialog_text(const uint8_t *data, uint64_t length) {
    if (length > BLOOD_DESKTOP_MAX_INPUT_BYTES || (!data && length)) return NULL;
    char *text = malloc(length + 1);
    if (text) {
        if (length) memcpy(text, data, length);
        text[length] = '\0';
    }
    return text;
}

static int32_t choose_path(int save,
    const uint8_t *title, uint64_t title_len, const uint8_t *prompt, uint64_t prompt_len,
    const uint8_t *dir, uint64_t dir_len, const uint8_t *name, uint64_t name_len,
    const uint8_t *exts, uint64_t exts_len, uint64_t *out_token, uint64_t *out_len) {
    if (!out_token || !out_len || out_token == out_len) return BLOOD_DESKTOP_ERR_INVALID_ARG;
    stub_clear_out(out_token, out_len);
    static void *lib;
    if (!lib) lib = dlopen("libgtk-3.so.0", RTLD_LAZY | RTLD_LOCAL);
    if (!lib) return BLOOD_DESKTOP_ERR_UNSUPPORTED;
#define LOAD(ret, fn, ...) ret (*fn)(__VA_ARGS__) = dlsym(lib, #fn); if (!fn) return BLOOD_DESKTOP_ERR_UNSUPPORTED
    LOAD(int, gtk_init_check, int *, char ***);
    LOAD(void *, gtk_file_chooser_native_new, const char *, void *, int, const char *, const char *);
    LOAD(void, gtk_file_chooser_set_do_overwrite_confirmation, void *, int);
    LOAD(int, gtk_file_chooser_set_current_folder, void *, const char *);
    LOAD(void, gtk_file_chooser_set_current_name, void *, const char *);
    LOAD(void *, gtk_file_filter_new, void);
    LOAD(void, gtk_file_filter_set_name, void *, const char *);
    LOAD(void, gtk_file_filter_add_pattern, void *, const char *);
    LOAD(void, gtk_file_chooser_add_filter, void *, void *);
    LOAD(int, gtk_native_dialog_run, void *);
    LOAD(void, gtk_native_dialog_destroy, void *);
    LOAD(void, gdk_display_flush, void *);
    LOAD(void *, gdk_display_get_default, void);
    LOAD(char *, gtk_file_chooser_get_filename, void *);
    LOAD(void, g_object_unref, void *);
    LOAD(void, g_free, void *);
#undef LOAD
    if (!gtk_init_check(NULL, NULL)) return BLOOD_DESKTOP_ERR_NO_APP;
    char *caption = dialog_text(title, title_len), *label = dialog_text(prompt, prompt_len);
    char *folder = dialog_text(dir, dir_len), *initial = dialog_text(name, name_len);
    char *types = dialog_text(exts, exts_len);
    int32_t status = BLOOD_DESKTOP_ERR_FAILED;
    if (!caption || !label || !folder || !initial || !types || desktop_path) goto done;
    void *panel = gtk_file_chooser_native_new(caption, NULL, save, prompt_len ? label : NULL, NULL);
    if (!panel) goto done;
    if (dir_len) gtk_file_chooser_set_current_folder(panel, folder);
    if (save && name_len) gtk_file_chooser_set_current_name(panel, initial);
    if (save) gtk_file_chooser_set_do_overwrite_confirmation(panel, 1);
    if (exts_len) {
        void *filter = gtk_file_filter_new();
        gtk_file_filter_set_name(filter, types);
        for (char *ext = types, *next = NULL; ext && *ext; ext = next) {
            next = strchr(ext, '\n');
            if (next) *next++ = '\0';
            char *pattern = malloc(strlen(ext) + 3);
            if (pattern) {
                strcpy(pattern, "*.");
                strcat(pattern, ext);
                gtk_file_filter_add_pattern(filter, pattern);
                free(pattern);
            }
        }
        gtk_file_chooser_add_filter(panel, filter);
    }
    if (gtk_native_dialog_run(panel) == -3) {
        char *path = gtk_file_chooser_get_filename(panel);
        if (path && *path && strlen(path) <= BLOOD_DESKTOP_MAX_RESULT_BYTES) {
            desktop_path = dialog_text((const uint8_t *)path, strlen(path));
            if (desktop_path) {
                *out_len = strlen(desktop_path);
                *out_token = ++desktop_token;
                status = BLOOD_DESKTOP_OK;
            }
        }
        g_free(path);
    } else status = BLOOD_DESKTOP_CANCELLED;
    gtk_native_dialog_destroy(panel);
    g_object_unref(panel);
    gdk_display_flush(gdk_display_get_default());
done:
    free(caption); free(label); free(folder); free(initial); free(types);
    return status;
}
