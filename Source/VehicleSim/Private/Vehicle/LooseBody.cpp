#include "Vehicle/LooseBody.h"

#include <cmath>

#include "Orbital/Constants.h"
#include "Orbital/Gravity.h"
#include "Orbital/Integrator.h"

namespace Vehicle
{
	namespace
	{
		Orbital::FVec3 EarthGravity(double, const Orbital::FStateVector& S)
		{
			using namespace Orbital::Constants;
			return Orbital::PointMassAcceleration(S.Position, Earth::Mu)
				+ Orbital::J2Acceleration(S.Position, Earth::Mu, Earth::J2, Earth::EquatorialRadius);
		}
	}

	FLooseBody::FLooseBody(const Orbital::FStateVector& InertialState, double StartTime)
		: GridState(InertialState)
		, GridTime(StartTime)
		, State(InertialState)
		, CurrentTime(StartTime)
	{
	}

	void FLooseBody::AdvanceTo(double Time)
	{
		if (Time <= CurrentTime)
		{
			return;
		}
		// A integração anda só em passos inteiros a partir do instante da soltura. O estado mostrado é um passo
		// parcial a partir do último passo inteiro, que não entra na integração: assim o resultado depende só do
		// instante, e não de como os quadros dividiram o caminho.
		while (GridTime + FixedTimeStep <= Time + 1e-9)
		{
			GridState = Orbital::StepRK4(GridState, GridTime, FixedTimeStep, EarthGravity);
			GridTime += FixedTimeStep;
		}
		const double Remainder = Time - GridTime;
		State = Remainder > 1e-9 ? Orbital::StepRK4(GridState, GridTime, Remainder, EarthGravity) : GridState;
		CurrentTime = Time;
	}
}
