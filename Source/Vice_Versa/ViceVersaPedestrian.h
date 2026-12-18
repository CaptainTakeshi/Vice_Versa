#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViceVersaPedestrian.generated.h"

class USceneComponent;
class UStaticMeshComponent;

/**
 * A paper-cutout person who walks a fixed route. The actor has no blocking
 * collision, so the player and the cars pass through it: this slice adds life
 * to the street, not hits. The feet follow the ground with a line trace.
 */
UCLASS()
class VICE_VERSA_API AViceVersaPedestrian : public AActor
{
	GENERATED_BODY()

public:
	AViceVersaPedestrian();

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& Transform) override;

	/** Walk the points in order. A loop starts again at the first point. */
	UFUNCTION(BlueprintCallable, Category = "Vice Versa")
	void SetRoute(const TArray<FVector>& InRoute, bool bInLoop);

	/** Walking speed in cm/s. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	float WalkSpeed = 110.0f;

	/** Turning speed in degrees per second. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	float TurnRate = 160.0f;

	/** Seconds spent standing at each route point. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	float StopTime = 1.2f;

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString ShirtMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Sun");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString PantsMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Roof");

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	FString SkinMaterial = TEXT("/Game/ViceVersa/Materials/MI_VV_Trim");

	/** Fixed route in world space. */
	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	TArray<FVector> Route;

	UPROPERTY(EditAnywhere, Category = "Vice Versa")
	bool bLoopRoute = true;

private:
	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> Root;

	/** Holds the torso, head and arms so the walk bob moves them together. */
	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> Body;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Torso;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Head;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> HipLeft;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> HipRight;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> ShoulderLeft;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USceneComponent> ShoulderRight;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> LegLeft;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> LegRight;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> ArmLeft;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> ArmRight;

	int32 RouteIndex = 0;
	float StopLeft = 0.0f;
	float WalkPhase = 0.0f;
	float WalkBlend = 0.0f;

	void FollowGround();
	void Animate();
	void ApplyMaterials();
};
