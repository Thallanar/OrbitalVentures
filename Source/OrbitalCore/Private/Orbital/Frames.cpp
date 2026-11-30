#include "Orbital/Frames.h"

#include <cmath>

#include "Orbital/Constants.h"

namespace Orbital
{
	namespace
	{
		FVec3 RotateAboutZ(const FVec3& V, double Angle)
		{
			const double CosA = std::cos(Angle);
			const double SinA = std::sin(Angle);
			return {V.X * CosA - V.Y * SinA, V.X * SinA + V.Y * CosA, V.Z};
		}
	}

	FVec3 InertialToEarthFixed(const FVec3& Inertial, double Time)
	{
		return RotateAboutZ(Inertial, -Constants::Earth::RotationRate * Time);
	}

	FVec3 EarthFixedToInertial(const FVec3& EarthFixed, double Time)
	{
		return RotateAboutZ(EarthFixed, Constants::Earth::RotationRate * Time);
	}

	FStateVector InertialStateToEarthFixed(const FStateVector& Inertial, double Time)
	{
		const FVec3 Position = InertialToEarthFixed(Inertial.Position, Time);
		const FVec3 Rotation(0.0, 0.0, Constants::Earth::RotationRate);
		return {Position, InertialToEarthFixed(Inertial.Velocity, Time) - Cross(Rotation, Position)};
	}

	FLocalFrame MakeLocalFrame(const FGeodeticCoordinates& Origin)
	{
		const double SinLat = std::sin(Origin.Latitude);
		const double CosLat = std::cos(Origin.Latitude);
		const double SinLon = std::sin(Origin.Longitude);
		const double CosLon = std::cos(Origin.Longitude);

		FLocalFrame Frame;
		Frame.Origin = GeodeticToCartesian(Origin);
		Frame.East = FVec3(-SinLon, CosLon, 0.0);
		Frame.North = FVec3(-SinLat * CosLon, -SinLat * SinLon, CosLat);
		Frame.Up = FVec3(CosLat * CosLon, CosLat * SinLon, SinLat);
		return Frame;
	}

	FVec3 EarthFixedToLocal(const FLocalFrame& Frame, const FVec3& EarthFixed)
	{
		return EarthFixedDirectionToLocal(Frame, EarthFixed - Frame.Origin);
	}

	FVec3 LocalToEarthFixed(const FLocalFrame& Frame, const FVec3& Local)
	{
		return Frame.Origin + Frame.East * Local.X + Frame.North * Local.Y + Frame.Up * Local.Z;
	}

	FVec3 EarthFixedDirectionToLocal(const FLocalFrame& Frame, const FVec3& Direction)
	{
		return {Dot(Direction, Frame.East), Dot(Direction, Frame.North), Dot(Direction, Frame.Up)};
	}
}
