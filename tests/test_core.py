import tempfile
import unittest
from pathlib import Path

from convert_filme.core import find_conversion_jobs, simplify_name


class SimplifyNameTests(unittest.TestCase):
    def test_removes_release_details(self):
        self.assertEqual(
            simplify_name("O.Filme.2024.1080p.BluRay.x264.mkv"),
            "O_Filme_2024",
        )

    def test_keeps_episode_identifier(self):
        self.assertEqual(
            simplify_name("Minha.Serie.S01E02.1080p.mkv"),
            "Minha_Serie_S01E02",
        )


class FindConversionJobsTests(unittest.TestCase):
    def test_finds_nested_mkv_and_outputs_only_to_destination_root(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            destination = source / "Filmes_Corrigidos"
            (source / "Drama").mkdir(parents=True)
            destination.mkdir()
            (source / "Drama" / "Filme.mkv").touch()
            (source / "Filmes_Corrigidos" / "Ignorar.mkv").touch()
            (source / "readme.txt").touch()

            jobs = find_conversion_jobs(source, destination)

            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0].source, source / "Drama" / "Filme.mkv")
            self.assertEqual(
                jobs[0].destination,
                destination / "Filme.mp4",
            )

    def test_disambiguates_simplified_names_within_same_folder(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            destination = root / "output"
            source.mkdir()
            (source / "Movie.BluRay.mkv").touch()
            (source / "Movie.WEBRip.mkv").touch()

            jobs = find_conversion_jobs(source, destination)

            self.assertEqual(
                [job.destination.name for job in jobs],
                ["Movie.mp4", "Movie__2.mp4"],
            )

    def test_rejects_destination_that_contains_source(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()

            with self.assertRaises(ValueError):
                find_conversion_jobs(source, root)


if __name__ == "__main__":
    unittest.main()
