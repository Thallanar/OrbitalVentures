#include <cmath>

#include "TestHarness.h"

#include "Orbital/Constants.h"
#include "Vehicle/LooseBody.h"

using namespace Vehicle;

namespace
{
	Orbital::FStateVector RestingAbove(double Height)
	{
		// Sobre o equador, parada no referencial inercial: só a gravidade age.
		return {{Orbital::Constants::Earth::EquatorialRadius + Height, 0.0, 0.0}, {0.0, 0.0, 0.0}};
	}
}

OV_TEST(LooseBodyFallsUnderGravity)
{
	FLooseBody Body(RestingAbove(100e3), 0.0);
	Body.AdvanceTo(10.0);
	// A 100 km, g ≈ 9,5 m/s² (ponto de massa mais J2 no equador): cai ~ g t² / 2 em 10 s.
	const double Radius = Orbital::Constants::Earth::EquatorialRadius + 100e3;
	const double G = Orbital::Constants::Earth::Mu / (Radius * Radius);
	const double Fallen = Radius - Body.GetState().Position.X;
	OV_CHECK_NEAR(Fallen, 0.5 * G * 100.0, 0.02 * 0.5 * G * 100.0);
}

OV_TEST(LooseBodyIgnoresHowTimeIsSplit)
{
	const Orbital::FStateVector Start{{6578e3, 0.0, 0.0}, {0.0, 7784.0, 50.0}};
	FLooseBody InOneGo(Start, 153.45);
	InOneGo.AdvanceTo(253.45);

	FLooseBody InFrames(Start, 153.45);
	double Time = 153.45;
	for (const double Frame : {0.016, 0.33, 0.07, 1.6, 0.5})
	{
		for (int Index = 0; Index < 40 && Time < 253.45; ++Index)
		{
			Time = std::min(253.45, Time + Frame);
			InFrames.AdvanceTo(Time);
		}
	}
	InFrames.AdvanceTo(253.45);

	OV_CHECK_NEAR(InFrames.GetState().Position.X, InOneGo.GetState().Position.X, 1e-6);
	OV_CHECK_NEAR(InFrames.GetState().Position.Y, InOneGo.GetState().Position.Y, 1e-6);
	OV_CHECK_NEAR(InFrames.GetState().Velocity.Z, InOneGo.GetState().Velocity.Z, 1e-9);
}
