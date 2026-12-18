#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaCar.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class AViceVersaPlayerCharacter;

/**
 * A paper-cut car the player can steal. Arcade movement only: no physics body
 * and no Chaos vehicle plugin. The car follows the ground with a line trace and
 * moves by sweep, so a wall stops it. The player character keeps the input and
 * the camera and sits in the driver seat, so the pause menu keeps working.
 */
UCLASS()
class VICE_VERSA_API AViceVersaCar : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaCar();

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& Transform) override;
#if WITH_EDITOR
	virtual void PostEditChangeProperty(FPropertyChangedEvent& PropertyChangedEvent) override;
#endif

	/** True while a character sits in the driver seat. */
	UFUNCTION(BlueprintPure, Category = "Vice Versa")
	bool IsDriven() const { return Driver.IsValid(); }

	/** Take the seat. The character stays the input owner. */
	void Enter(AViceVersaPlayerCharacter* NewDriver);

	/** Leave the seat and stop the car. */
	void Exit();

	/** Input from the driver, each -1 to 1. */
	void SetDriveInput(float InThrottle, float InSteer, bool bInHandbrake);

	/** World pose of the seat: the character capsule sits here while driving. */
	FVector GetDriverSeatLocation() const;

	/**
	 * Drive a fixed route with no driver. Used by the town traffic cars.
	 * StartIndex picks the first target point, so two cars can share a loop.
	 */
	UFUNCTION(BlueprintCallable, Category = "Vice Versa")
	void SetRoute(const TArray<FVector>& InRoute, int32 StartIndex = 0);

	/** When true, the car follows Route by itself. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	bool bAutoDrive = false;

	/** Fixed route in world space, followed in a loop. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	TArray<FVector> Route;

	/** Cruise speed on the route in cm/s. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	float RouteSpeed = 700.0f;

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString BodyMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Sun");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString TrimMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Trim");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString GlassMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Glass");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString WheelMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Roof");

private:
	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UBoxComponent> Collision;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Body;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Roof;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Windshield;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> RearWindow;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TArray<TObjectPtr<UStaticMeshComponent>> Wheels;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TArray<TObjectPtr<USceneComponent>> WheelPivots;

	UPROPERTY()
	TWeakObjectPtr<AViceVersaPlayerCharacter> Driver;

	float Speed = 0.0f;
	float Throttle = 0.0f;
	float Steer = 0.0f;
	bool bHandbrake = false;
	float WheelAngle = 0.0f;

	// Reflected so PIE copies it from the saved level actor. A plain member
	// came back as zero, which sent the mid-street traffic car the wrong way.
	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	int32 RouteIndex = 0;

	void AutoDrive(float DeltaSeconds);
	void Move(float DeltaSeconds);
	void FollowGround(float DeltaSeconds);
	void SpinWheels(float DeltaSeconds);
	void ApplyMaterials();
};
