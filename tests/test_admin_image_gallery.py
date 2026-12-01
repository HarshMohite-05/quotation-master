from unittest.mock import patch
from ui.admin import image_library


def test_gallery_finds_folder_images_ignores_missing_catalog_and_deduplicates(tmp_path):
    directory=tmp_path/'assets'/'plant_images';directory.mkdir(parents=True)
    image=directory/'STP.jpg';image.write_bytes(b'fixture')
    (directory/'notes.txt').write_text('metadata')
    catalog=[{'file_path':str(image)},{'file_path':str(directory/'missing.png')}]
    with patch.object(image_library,'BASE_DIR',tmp_path),patch.object(image_library,'STORAGE_ROOT',tmp_path/'storage'),patch.object(image_library,'get_plant_images_catalog',return_value=catalog):
        assert image_library.gallery_images()==[image]
