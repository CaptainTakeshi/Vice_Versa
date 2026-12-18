#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "ViceVersaPlayerCharacter.generated.h"

class AViceVersaCar;
class UCameraComponent;
class USpringArmComponent;
class UStaticMeshComponent;

/**
 * Step 3 player character. A standard ACharacter capsule with a spring-arm
 * camera and classic axis bindings, so Play spawns on the sand and walks.
 * The body is a paper-cut box and sphere until real character art arrives.
 */
UCLASS()
class VICE_VERSA_API AViceVersaPlayerCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AViceVersaPlayerCharacter();

	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UFUNCTION()
	void OpenGameSettings();

	/** Called by the pause menu's Retry Checkpoint line. Public so the menu can bind it. */
	UFUNCTION()
	void RetryFromPaperPause();

	/** Called by the pause menu's Restart Mission line. Public so the menu can bind it. */
	UFUNCTION()
	void RestartFromPaperPause();

	/** True while the character sits in a car. */
	UFUNCTION(BlueprintPure, Category = "Vice Versa")
	bool IsDriving() const { return DrivenCar.IsValid(); }

private:
	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<USpringArmComponent> CameraBoom;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UCameraComponent> FollowCamera;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Body;

	UPROPERTY(VisibleAnywhere, Category = "Vice Versa")
	TObjectPtr<UStaticMeshComponent> Head;

	/** The car in the driver seat, if any. The character keeps the input while driving. */
	UPROPERTY()
	TWeakObjectPtr<AViceVersaCar> DrivenCar;

	float DriveThrottle = 0.0f;
	float DriveSteer = 0.0f;
	bool bDriveHandbrake = false;

	void ToggleCar();
	void EnterCar(AViceVersaCar* Car);
	void ExitCar();

	void MoveForward(float Value);
	void MoveRight(float Value);
	void Turn(float Value);
	void LookUp(float Value);
	void BeginJump();
	void EndJump();
};
