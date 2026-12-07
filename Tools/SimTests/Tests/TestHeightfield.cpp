#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>

#include "TestHarness.h"

#include "Terrain/Heightfield.h"

using namespace Terrain;

namespace
{
	/** Um plano inclinado: z = 2 + 0,1 x − 0,05 y. A interpolação e a normal de um plano são exatas. */
	FHeightfield MakeRamp()
	{
		FHeightfield Field(11, 6, 5.0, -25.0, -10.0);
		for (int Row = 0; Row < Field.GetRows(); ++Row)
		{
			for (int Column = 0; Column < Field.GetColumns(); ++Column)
			{
				const double X = Field.GetOriginX() + Column * Field.GetSpacing();
				const double Y = Field.GetOriginY() + Row * Field.GetSpacing();
				Field.Set(Column, Row, static_cast<float>(2.0 + 0.1 * X - 0.05 * Y));
			}
		}
		return Field;
	}

	std::string TempPath(const char* Name)
	{
		return std::string("/tmp/") + Name;
	}
}

OV_TEST(HeightfieldDescribesItsGrid)
{
	const FHeightfield Field = MakeRamp();
	OV_CHECK(Field.GetColumns() == 11 && Field.GetRows() == 6);
	OV_CHECK_NEAR(Field.GetWidth(), 50.0, 1e-12);
	OV_CHECK_NEAR(Field.GetDepth(), 25.0, 1e-12);
	OV_CHECK(Field.Contains(0.0, 0.0));
	OV_CHECK(Field.Contains(25.0, 15.0));
	OV_CHECK(!Field.Contains(25.1, 0.0));
	OV_CHECK(!Field.Contains(0.0, -10.1));
}

OV_TEST(HeightfieldInterpolatesBetweenPoints)
{
	const FHeightfield Field = MakeRamp();
	// Nos pontos da grade, a altura é a guardada; entre eles, um plano continua plano.
	OV_CHECK_NEAR(Field.Sample(-25.0, -10.0), 2.0 - 2.5 + 0.5, 1e-6);
	OV_CHECK_NEAR(Field.Sample(1.3, 2.7), 2.0 + 0.13 - 0.135, 1e-6);
	OV_CHECK_NEAR(Field.Sample(17.5, 12.5), 2.0 + 1.75 - 0.625, 1e-6);
	// Fora da grade, vale a borda mais próxima.
	OV_CHECK_NEAR(Field.Sample(100.0, 0.0), Field.Sample(25.0, 0.0), 1e-6);
	OV_CHECK_NEAR(Field.Sample(0.0, -50.0), Field.Sample(0.0, -10.0), 1e-6);
	OV_CHECK_NEAR(Field.MinHeight(), 2.0 - 2.5 - 0.75, 1e-6);
	OV_CHECK_NEAR(Field.MaxHeight(), 2.0 + 2.5 + 0.5, 1e-6);
}

OV_TEST(HeightfieldNormalPointsAwayFromTheSlope)
{
	const FHeightfield Field = MakeRamp();
	const FTerrainNormal Normal = Field.Normal(0.0, 0.0);
	// O plano sobe 0,1 em X e desce 0,05 em Y: a normal é (−0,1, 0,05, 1), normalizada.
	const double Length = std::sqrt(0.01 + 0.0025 + 1.0);
	OV_CHECK_NEAR(Normal.X, -0.1 / Length, 1e-6);
	OV_CHECK_NEAR(Normal.Y, 0.05 / Length, 1e-6);
	OV_CHECK_NEAR(Normal.Z, 1.0 / Length, 1e-6);

	const FTerrainNormal Flat = FHeightfield(4, 4, 1.0, 0.0, 0.0, 7.0f).Normal(1.5, 1.5);
	OV_CHECK_NEAR(Flat.Z, 1.0, 1e-12);
}

OV_TEST(HeightfieldSurvivesTheFile)
{
	const FHeightfield Field = MakeRamp();
	const std::string Path = TempPath("ov_heightfield_test.ovhf");
	std::string Error;
	OV_CHECK(SaveHeightfield(Field, Path, &Error));

	FHeightfield Loaded;
	OV_CHECK(LoadHeightfield(Path, Loaded, &Error));
	OV_CHECK(Loaded.GetColumns() == Field.GetColumns() && Loaded.GetRows() == Field.GetRows());
	OV_CHECK(Loaded.GetSpacing() == Field.GetSpacing());
	OV_CHECK(Loaded.GetOriginX() == Field.GetOriginX() && Loaded.GetOriginY() == Field.GetOriginY());
	OV_CHECK(Loaded.GetHeights() == Field.GetHeights());
	std::remove(Path.c_str());
}

OV_TEST(HeightfieldRejectsOtherFiles)
{
	const std::string Path = TempPath("ov_heightfield_bad.ovhf");
	{
		std::ofstream File(Path, std::ios::binary);
		File << "nao sou um relevo";
	}
	FHeightfield Loaded;
	std::string Error;
	OV_CHECK(!LoadHeightfield(Path, Loaded, &Error));
	OV_CHECK(!Error.empty());
	OV_CHECK(Loaded.IsEmpty());
	OV_CHECK(!LoadHeightfield(TempPath("ov_heightfield_nao_existe.ovhf"), Loaded, &Error));
	std::remove(Path.c_str());
}
