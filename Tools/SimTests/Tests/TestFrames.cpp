#include <cmath>

#include "TestHarness.h"

#include "Orbital/Constants.h"
#include "Orbital/Frames.h"
#include "Orbital/Geodesy.h"
#include "Orbital/MathUtil.h"

using namespace Orbital;

OV_TEST(EarthFixedRoundTrip)
{
	const FVec3 Point(4.2e6, -3.1e6, 2.7e6);
	for (const double Time : {0.0, 437.0, 86400.0, -3600.0})
	{
		OV_CHECK(Length(EarthFixedToInertial(InertialToEarthFixed(Point, Time), Time) - Point) < 1e-6);
	}
}

OV_TEST(EarthCompletesOneTurnPerSiderealDay)
{
	const FVec3 Pad = GeodeticToCartesian({DegToRad(-2.31770), DegToRad(-44.36779), 0.0});
	const FVec3 AfterOneDay = EarthFixedToInertial(Pad, Constants::Earth::SiderealDay);
	// O WGS84 define a rotação arredondada (7,292115e-5 rad/s). Contra o dia sideral publicado, isso sobra
	// 7,4e-7 rad por volta: 4,7 m na plataforma de Alcântara. Um erro de sinal ou de unidade daria milhares de km.
	OV_CHECK(Length(AfterOneDay - Pad) < 10.0);
	const FVec3 AfterHalfDay = EarthFixedToInertial(Pad, 0.5 * Constants::Earth::SiderealDay);
	OV_CHECK_NEAR(Dot(Normalized(FVec3(AfterHalfDay.X, AfterHalfDay.Y, 0.0)), Normalized(FVec3(Pad.X, Pad.Y, 0.0))), -1.0, 1e-9);
}

OV_TEST(PadIsStillInTheEarthFixedFrame)
{
	// Um ponto parado na plataforma gira no referencial inercial; no fixo na Terra ele não se move.
	const FVec3 Pad = GeodeticToCartesian({DegToRad(-2.31770), DegToRad(-44.36779), 0.0});
	const FVec3 Rotation(0.0, 0.0, Constants::Earth::RotationRate);
	for (const double Time : {0.0, 120.0, 3600.0})
	{
		const FVec3 InertialPosition = EarthFixedToInertial(Pad, Time);
		const FStateVector EarthFixed = InertialStateToEarthFixed({InertialPosition, Cross(Rotation, InertialPosition)}, Time);
		OV_CHECK(Length(EarthFixed.Position - Pad) < 1e-6);
		OV_CHECK(Length(EarthFixed.Velocity) < 1e-9);
	}
}

OV_TEST(LocalFrameAxes)
{
	const FGeodeticCoordinates Origin{DegToRad(-2.31770), DegToRad(-44.36779), 0.0};
	const FLocalFrame Frame = MakeLocalFrame(Origin);

	OV_CHECK_NEAR(Length(Frame.East), 1.0, 1e-12);
	OV_CHECK_NEAR(Length(Frame.North), 1.0, 1e-12);
	OV_CHECK_NEAR(Dot(Frame.East, Frame.North), 0.0, 1e-12);
	// Leste × norte = cima: sistema destro.
	OV_CHECK(Length(Cross(Frame.East, Frame.North) - Frame.Up) < 1e-12);
	OV_CHECK(Length(Frame.Up - GeodeticUp(Frame.Origin)) < 1e-12);
	OV_CHECK_NEAR(Frame.North.Z, std::cos(Origin.Latitude), 1e-12);
}

OV_TEST(LocalCoordinatesOfNearbyPoints)
{
	const FGeodeticCoordinates Origin{DegToRad(-2.31770), DegToRad(-44.36779), 0.0};
	const FLocalFrame Frame = MakeLocalFrame(Origin);

	OV_CHECK(Length(EarthFixedToLocal(Frame, Frame.Origin)) < 1e-9);

	const FVec3 Above = EarthFixedToLocal(Frame, GeodeticToCartesian({Origin.Latitude, Origin.Longitude, 1000.0}));
	OV_CHECK_NEAR(Above.X, 0.0, 1e-6);
	OV_CHECK_NEAR(Above.Y, 0.0, 1e-6);
	OV_CHECK_NEAR(Above.Z, 1000.0, 1e-6);

	// 0,001° ao norte são ~110,6 m perto do equador; a curvatura rebaixa o ponto em menos de 1 mm.
	const FVec3 North = EarthFixedToLocal(Frame, GeodeticToCartesian({Origin.Latitude + DegToRad(0.001), Origin.Longitude, 0.0}));
	OV_CHECK_NEAR(North.Y, 110.57, 0.05);
	OV_CHECK_NEAR(North.X, 0.0, 1e-6);
	OV_CHECK(North.Z < 0.0 && North.Z > -0.01);

	const FVec3 Local(1234.5, -678.9, 42.0);
	OV_CHECK(Length(EarthFixedToLocal(Frame, LocalToEarthFixed(Frame, Local)) - Local) < 1e-6);
}
