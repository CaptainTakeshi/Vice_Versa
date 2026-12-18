#include "ViceVersaCar.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"
#include "ViceVersaPlayerCharacter.h"

namespace
{
	// The actor origin is the middle of the collision box, 60 cm over the ground.
	constexpr float RideHeight = 60.0f;
	constexpr float WheelRadius = 35.0f;
	constexpr float MaxForwardSpeed = 1800.0f;
	constexpr float MaxReverseSpeed = -650.0f;
	constexpr float EngineAccel = 780.0f;
	constexpr float BrakeAccel = 1600.0f;
	constexpr float CoastDrag = 0.8f;
	constexpr float HandbrakeDrag = 6.0f;
	// Degrees per second at full grip. Grip builds with speed, so a parked car
	// does not spin on the spot.
	constexpr float SteerRate = 85.0f;
	constexpr float FullGripSpeed = 550.0f;

	// Town traffic shove: a box just past the bumper, wider than the body, moves a
	// pawn in the road clear of the car so the car never brakes for a person.
	constexpr float PushCenterAhead = 260.0f;
	constexpr float PushHalfLength = 140.0f;
	constexpr float PushHalfWidth = 120.0f;
	constexpr float PushHalfHeight = 80.0f;
	constexpr float PushForwardScale = 1.2f;
	constexpr float PushMinSpeed = 50.0f;

	// A route car needs a usable route: two points that differ and a speed above
	// zero. A designer can tick bAutoDrive without one, which would leave the car
	// parked and refuse a driver (a dead car), so warn and hand it back to the
	// player as a normal car.
	void SanitizeAutoDrive(AViceVersaCar& Car)
	{
		if (!Car.bAutoDrive)
		{
			return;
		}
		bool bHasTwoPoints = false;
		for (int32 Index = 1; Index < Car.Route.Num() && !bHasTwoPoints; ++Index)
		{
			bHasTwoPoints = FVector::DistSquared(Car.Route[0], Car.Route[Index]) > 1.0f;
		}
		if (bHasTwoPoints && Car.RouteSpeed > 0.0f)
		{
			return;
		}
		Car.bAutoDrive = false;
		UE_LOG(LogTemp, Warning, TEXT("ViceVersa car: %s has AutoDrive but no usable route; traffic off"),
			*Car.GetActorNameOrLabel());
	}
}

AViceVersaCar::AViceVersaCar()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;

	Collision = CreateDefaultSubobject<UBoxComponent>(TEXT("Collision"));
	SetRootComponent(Collision);
	// Leave clearance for camber and grade breaks under the bumpers.
	Collision->SetBoxExtent(FVector(190.0f, 92.0f, 46.0f));
	Collision->SetMobility(EComponentMobility::Movable);
	Collision->SetCollisionProfileName(TEXT("BlockAll"));
	Collision->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Collision->SetCanEverAffectNavigation(false);
	Collision->SetHiddenInGame(true);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Cube = CubeFinder.Object;
	UStaticMesh* Cylinder = CylinderFinder.Object;

	// Body, cabin and glass, all flat paper boxes. The car faces +X.
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Collision);
	Body->SetStaticMesh(Cube);
	Body->SetRelativeScale3D(FVector(3.9f, 1.84f, 0.6f));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCastShadow(false);
	Body->SetMobility(EComponentMobility::Movable);

	Roof = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Roof"));
	Roof->SetupAttachment(Collision);
	Roof->SetStaticMesh(Cube);
	Roof->SetRelativeLocation(FVector(-25.0f, 0.0f, 57.0f));
	Roof->SetRelativeScale3D(FVector(1.9f, 1.52f, 0.55f));
	Roof->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Roof->SetCastShadow(false);
	Roof->SetMobility(EComponentMobility::Movable);

	Windshield = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Windshield"));
	Windshield->SetupAttachment(Collision);
	Windshield->SetStaticMesh(Cube);
	Windshield->SetRelativeLocation(FVector(71.0f, 0.0f, 57.0f));
	Windshield->SetRelativeScale3D(FVector(0.05f, 1.4f, 0.4f));
	Windshield->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Windshield->SetCastShadow(false);
	Windshield->SetMobility(EComponentMobility::Movable);

	RearWindow = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RearWindow"));
	RearWindow->SetupAttachment(Collision);
	RearWindow->SetStaticMesh(Cube);
	RearWindow->SetRelativeLocation(FVector(-121.0f, 0.0f, 57.0f));
	RearWindow->SetRelativeScale3D(FVector(0.05f, 1.4f, 0.4f));
	RearWindow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RearWindow->SetCastShadow(false);
	RearWindow->SetMobility(EComponentMobility::Movable);

	// Four wheels on their own pivots, so the spin is a pitch on the pivot.
	// The cylinder is laid on its side with a 90 degree roll, which puts its
	// axis across the car.
	const float WheelX[] = { 130.0f, 130.0f, -130.0f, -130.0f };
	const float WheelY[] = { -95.0f, 95.0f, -95.0f, 95.0f };
	for (int32 Index = 0; Index < 4; ++Index)
	{
		USceneComponent* Pivot = CreateDefaultSubobject<USceneComponent>(
			*FString::Printf(TEXT("WheelPivot%d"), Index));
		Pivot->SetupAttachment(Collision);
		Pivot->SetRelativeLocation(FVector(WheelX[Index], WheelY[Index], -25.0f));
		WheelPivots.Add(Pivot);

		UStaticMeshComponent* Wheel = CreateDefaultSubobject<UStaticMeshComponent>(
			*FString::Printf(TEXT("Wheel%d"), Index));
		Wheel->SetupAttachment(Pivot);
		Wheel->SetStaticMesh(Cylinder);
		Wheel->SetRelativeRotation(FRotator(0.0f, 0.0f, 90.0f));
		Wheel->SetRelativeScale3D(FVector(0.7f, 0.7f, 0.25f));
		Wheel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Wheel->SetCastShadow(false);
		Wheel->SetMobility(EComponentMobility::Movable);
		Wheels.Add(Wheel);
	}

	ApplyMaterials();
}

void AViceVersaCar::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyMaterials();
	SanitizeAutoDrive(*this);
}

#if WITH_EDITOR
void AViceVersaCar::PostEditChangeProperty(FPropertyChangedEvent& PropertyChangedEvent)
{
	Super::PostEditChangeProperty(PropertyChangedEvent);

	// Warn in the details panel as soon as the designer sets a state the car
	// cannot drive: auto drive with no usable route. Sanitize turns it off and
	// logs the reason, so the mistake shows at edit time, not first at play.
	const FName MemberName = PropertyChangedEvent.GetMemberPropertyName();
	if (MemberName == GET_MEMBER_NAME_CHECKED(AViceVersaCar, bAutoDrive) ||
		MemberName == GET_MEMBER_NAME_CHECKED(AViceVersaCar, Route) ||
		MemberName == GET_MEMBER_NAME_CHECKED(AViceVersaCar, RouteSpeed))
	{
		SanitizeAutoDrive(*this);
	}
}
#endif

void AViceVersaCar::ApplyMaterials()
{
	UMaterialInterface* Paint = LoadObject<UMaterialInterface>(nullptr, *BodyMaterial);
	UMaterialInterface* Trim = LoadObject<UMaterialInterface>(nullptr, *TrimMaterial);
	UMaterialInterface* Glass = LoadObject<UMaterialInterface>(nullptr, *GlassMaterial);
	UMaterialInterface* Rubber = LoadObject<UMaterialInterface>(nullptr, *WheelMaterial);

	if (Body && Paint)
	{
		Body->SetMaterial(0, Paint);
	}
	if (Roof && Trim)
	{
		Roof->SetMaterial(0, Trim);
	}
	if (Windshield && Glass)
	{
		Windshield->SetMaterial(0, Glass);
	}
	if (RearWindow && Glass)
	{
		RearWindow->SetMaterial(0, Glass);
	}
	if (Rubber)
	{
		for (UStaticMeshComponent* Wheel : Wheels)
		{
			if (Wheel)
			{
				Wheel->SetMaterial(0, Rubber);
			}
		}
	}
}

FVector AViceVersaCar::GetDriverSeatLocation() const
{
	if (Collision == nullptr)
	{
		return GetActorLocation();
	}
	// Driver on the left, which is -Y, a little behind the middle of the car.
	return Collision->GetComponentTransform().TransformPosition(FVector(30.0f, -42.0f, 70.0f));
}

void AViceVersaCar::Enter(AViceVersaPlayerCharacter* NewDriver)
{
	if (NewDriver == nullptr)
	{
		return;
	}

	// A route car belongs to the town, not to the player. Refuse the seat so the
	// car cannot leave its line.
	if (bAutoDrive)
	{
		UE_LOG(LogTemp, Display, TEXT("ViceVersa car: %s is on a traffic route, no entry"),
			*GetActorNameOrLabel());
		return;
	}

	Driver = NewDriver;
	Throttle = 0.0f;
	Steer = 0.0f;
	bHandbrake = true;
	Speed = 0.0f;
	UE_LOG(LogTemp, Display, TEXT("ViceVersa car: driver in %s"), *GetActorNameOrLabel());
}

void AViceVersaCar::Exit()
{
	Driver.Reset();
	Throttle = 0.0f;
	Steer = 0.0f;
	bHandbrake = false;
	Speed = 0.0f;
}

void AViceVersaCar::SetDriveInput(float InThrottle, float InSteer, bool bInHandbrake)
{
	Throttle = FMath::Clamp(InThrottle, -1.0f, 1.0f);
	Steer = FMath::Clamp(InSteer, -1.0f, 1.0f);
	bHandbrake = bInHandbrake;
}

void AViceVersaCar::SetRoute(const TArray<FVector>& InRoute, int32 StartIndex)
{
	Route = InRoute;
	RouteIndex = Route.Num() > 0 ? FMath::Clamp(StartIndex, 0, Route.Num() - 1) : 0;
	bAutoDrive = Route.Num() > 1;
	Throttle = 0.0f;
	Steer = 0.0f;
	bHandbrake = false;
	Speed = 0.0f;
}

void AViceVersaCar::AutoDrive(float DeltaSeconds)
{
	if (Route.Num() < 2)
	{
		Throttle = 0.0f;
		Steer = 0.0f;
		bHandbrake = false;
		return;
	}

	// Route is EditAnywhere: a shortened array must not index out of range.
	RouteIndex = FMath::Clamp(RouteIndex, 0, Route.Num() - 1);

	// At the far end the car wraps back to the first point. That keeps traffic
	// on the asphalt and off the fences that line the sand beside the road.
	if (Route.Num() == 2 && RouteIndex == 1)
	{
		FVector EndDelta = Route[1] - GetActorLocation();
		EndDelta.Z = 0.0f;
		if (EndDelta.SizeSquared() < FMath::Square(300.0f))
		{
			FVector Start = Route[0];
			Start.Z = GetActorLocation().Z;
			SetActorLocationAndRotation(Start, GetActorRotation(), false, nullptr,
				ETeleportType::TeleportPhysics);
			Speed = RouteSpeed;
			Throttle = 0.0f;
			Steer = 0.0f;
			bHandbrake = false;
			return;
		}
	}

	// A car is long, so take the next point while the old one is still ahead.
	FVector Delta = Route[RouteIndex] - GetActorLocation();
	Delta.Z = 0.0f;
	if (Delta.SizeSquared() < FMath::Square(300.0f))
	{
		RouteIndex = (RouteIndex + 1) % Route.Num();
		Delta = Route[RouteIndex] - GetActorLocation();
		Delta.Z = 0.0f;
	}
	if (Delta.SizeSquared() < 1.0f)
	{
		Throttle = 0.0f;
		Steer = 0.0f;
		bHandbrake = false;
		return;
	}

	const float YawError = FMath::FindDeltaAngleDegrees(
		GetActorRotation().Yaw, Delta.Rotation().Yaw);
	Steer = FMath::Clamp(YawError / 35.0f, -1.0f, 1.0f);

	// Slow down for a bend. The car turns best at full grip, but the route needs
	// time to follow the curve, so a turn point caps the cruise speed.
	float TargetSpeed = RouteSpeed;
	if (FMath::Abs(YawError) > 30.0f)
	{
		TargetSpeed = FMath::Min(TargetSpeed, 450.0f);
	}
	if (FMath::Abs(YawError) > 70.0f)
	{
		TargetSpeed = FMath::Min(TargetSpeed, 260.0f);
	}

	if (Speed > TargetSpeed + 60.0f)
	{
		Throttle = Speed > 120.0f ? -0.4f : 0.0f;
	}
	else if (Speed < TargetSpeed - 40.0f)
	{
		Throttle = 1.0f;
	}
	else
	{
		Throttle = 0.0f;
	}
	bHandbrake = false;
}

void AViceVersaCar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	SanitizeAutoDrive(*this);

	if (!Driver.IsValid())
	{
		if (bAutoDrive)
		{
			AutoDrive(DeltaSeconds);
		}
		else
		{
			Throttle = 0.0f;
			Steer = 0.0f;
			bHandbrake = false;
		}
	}

	FollowGround(DeltaSeconds);
	Move(DeltaSeconds);
	SpinWheels(DeltaSeconds);
}

void AViceVersaCar::FollowGround(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (World == nullptr)
	{
		return;
	}

	const FVector Location = GetActorLocation();
	FHitResult Ground;
	FCollisionQueryParams Params(FName(TEXT("ViceVersaCarGround")), false, this);
	if (World->LineTraceSingleByChannel(Ground, Location + FVector(0.0f, 0.0f, 250.0f),
		Location - FVector(0.0f, 0.0f, 600.0f), ECC_Visibility, Params))
	{
		// Keep the swept box parallel to a ramp. A level bumper can strike the
		// road before the center probe has time to climb with it.
		if (Ground.ImpactNormal.Z > 0.85)
		{
			const FVector Heading = FRotator(0, GetActorRotation().Yaw, 0).Vector();
			const FVector Along = Heading - FVector::UpVector * (FVector::DotProduct(Heading, Ground.ImpactNormal) / Ground.ImpactNormal.Z);
			const FRotator Slope = FRotationMatrix::MakeFromXZ(Along, Ground.ImpactNormal).Rotator();
			const double TargetZ = Ground.ImpactPoint.Z + RideHeight / Ground.ImpactNormal.Z;
			const double NewZ = FMath::Max(TargetZ, FMath::FInterpTo(Location.Z, TargetZ, DeltaSeconds, 14.0));
			SetActorLocationAndRotation(FVector(Location.X, Location.Y, NewZ), Slope, false);
		}
	}
}

void AViceVersaCar::Move(float DeltaSeconds)
{
	// W accelerates, S brakes and then reverses, and no key coasts to a stop.
	if (Throttle > 0.05f)
	{
		Speed += EngineAccel * Throttle * DeltaSeconds;
	}
	else if (Throttle < -0.05f)
	{
		const float Decel = Speed > 0.0f ? BrakeAccel : EngineAccel * 0.6f;
		Speed -= Decel * -Throttle * DeltaSeconds;
	}
	else
	{
		Speed *= FMath::Exp(-CoastDrag * DeltaSeconds);
		if (FMath::Abs(Speed) < 5.0f)
		{
			Speed = 0.0f;
		}
	}

	if (bHandbrake)
	{
		Speed *= FMath::Exp(-HandbrakeDrag * DeltaSeconds);
	}

	Speed = FMath::Clamp(Speed, MaxReverseSpeed, MaxForwardSpeed);

	// Grip grows with speed, so the car steers on the move and sits still at rest.
	const float Grip = FMath::Clamp(FMath::Abs(Speed) / FullGripSpeed, 0.0f, 1.0f);
	const float ReverseSign = Speed >= 0.0f ? 1.0f : -1.0f;
	const float Yaw = GetActorRotation().Yaw + Steer * SteerRate * Grip * ReverseSign * DeltaSeconds;
	FRotator Attitude = GetActorRotation();
	Attitude.Yaw = Yaw;
	SetActorRotation(Attitude);

	// Traffic does not stop for a person in the road. A pawn just ahead is nudged
	// at the car's pace, a little faster than the car moves, so the sweep below
	// sees a clear road and the route and cruise speed hold.
	if (bAutoDrive && Speed > PushMinSpeed)
	{
		UWorld* World = GetWorld();
		if (World != nullptr)
		{
			const FVector Forward = GetActorForwardVector();
			const FCollisionShape PushBox = FCollisionShape::MakeBox(
				FVector(PushHalfLength, PushHalfWidth, PushHalfHeight));
			const FVector PushCenter = GetActorLocation() + Forward * PushCenterAhead;
			FCollisionQueryParams PushParams(FName(TEXT("ViceVersaCarPush")), false, this);
			TArray<FOverlapResult> Ahead;
			if (World->OverlapMultiByObjectType(Ahead, PushCenter, GetActorQuat(),
				FCollisionObjectQueryParams(ECC_Pawn), PushBox, PushParams))
			{
				for (const FOverlapResult& Overlap : Ahead)
				{
					AActor* PawnAhead = Overlap.GetActor();
					if (PawnAhead == nullptr)
					{
						continue;
					}
					// Shove to the side as well as ahead, so the pawn leaves the lane and
					// the car drives on instead of carrying them down the road.
					const float SideDot = FVector::DotProduct(
						PawnAhead->GetActorLocation() - GetActorLocation(), GetActorRightVector());
					const float SideSign = SideDot > 0.0f ? 1.0f : -1.0f;
					const FVector Push = (Forward * PushForwardScale + GetActorRightVector() * SideSign)
						* Speed * DeltaSeconds;
					PawnAhead->AddActorWorldOffset(Push, true);
				}
			}
		}
	}

	if (FMath::Abs(Speed) > 1.0f)
	{
		FHitResult Hit;
		AddActorWorldOffset(GetActorForwardVector() * Speed * DeltaSeconds, true, &Hit);
		if (Hit.bBlockingHit)
		{
			// A wall takes the speed out of the car, so it does not grind through.
			Speed = FMath::Sign(Speed) * FMath::Min(FMath::Abs(Speed) * 0.25f, 200.0f);
		}
	}
}

void AViceVersaCar::SpinWheels(float DeltaSeconds)
{
	WheelAngle = FMath::Fmod(WheelAngle + FMath::RadiansToDegrees(Speed * DeltaSeconds / WheelRadius), 360.0f);
	for (USceneComponent* Pivot : WheelPivots)
	{
		if (Pivot)
		{
			Pivot->SetRelativeRotation(FRotator(WheelAngle, 0.0f, 0.0f));
		}
	}
}
