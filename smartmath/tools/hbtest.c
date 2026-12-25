// shape each stdin line with the given font and print what is drawn (glyph names -> text)
#include <hb.h>
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
  hb_blob_t *blob = hb_blob_create_from_file(argv[1]);
  hb_face_t *face = hb_face_create(blob, 0);
  hb_font_t *font = hb_font_create(face);
  const char *shapers[] = {"wasm", "ot", NULL};
  char line[4096], name[64];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0;
    hb_buffer_t *buf = hb_buffer_create();
    hb_buffer_add_utf8(buf, line, -1, 0, -1);
    hb_buffer_guess_segment_properties(buf);
    hb_shape_full(font, buf, NULL, 0, shapers);
    unsigned n; hb_glyph_info_t *g = hb_buffer_get_glyph_infos(buf, &n);
    printf("%s\t", line);
    for (unsigned i = 0; i < n; i++) { hb_font_glyph_to_string(font, g[i].codepoint, name, sizeof name); printf("%s ", name); }
    printf("\n");
    hb_buffer_destroy(buf);
  }
}
