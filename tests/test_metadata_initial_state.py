"""Non-régression : les métadonnées sont un onglet à part entière."""
from pathlib import Path
import unittest

BASE = Path(__file__).resolve().parents[1] / 'web'


class MetadataTabsTests(unittest.TestCase):
    def test_metadata_is_third_tab_no_bottom_drawer(self):
        html = (BASE / 'index.html').read_text(encoding='utf-8')
        for name in ('preview', 'details', 'metadata'):
            self.assertIn('id="tab-' + name + '"', html)
        self.assertIn('<section class="metadata" id="metadata" role="tabpanel" aria-labelledby="tab-metadata" hidden>', html)
        self.assertIn('id="meta-empty"', html)
        self.assertIn('id="meta-form" hidden', html)
        self.assertNotIn('id="btn-toggle-meta"', html)
        self.assertNotIn('class="meta-header"', html)

    def test_navigation_and_selection_are_consistent(self):
        js = (BASE / 'app.js').read_text(encoding='utf-8')
        self.assertIn("const chosen=['preview','details','metadata'].includes(tab)", js)
        self.assertIn("$('metadata').hidden=chosen!=='metadata'", js)
        self.assertIn("wireTabs(['tab-preview','tab-details','tab-metadata'],setDocumentTab)", js)
        self.assertIn("$('meta-form').hidden=!on", js)
        self.assertIn("setDocumentTab('preview');", js)
        self.assertNotIn('setMetadataCollapsed', js)
        self.assertNotIn('Métadonnées repliées au démarrage', js)

    def test_tag_cloud_remains_available(self):
        html = (BASE / 'index.html').read_text(encoding='utf-8')
        self.assertIn('id="tag-cloud-panel"', html)
        self.assertIn('id="tag-cloud"', html)

if __name__ == '__main__':
    unittest.main()
