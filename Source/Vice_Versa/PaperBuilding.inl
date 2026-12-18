// Included inside PaperFL. All positions are tile-local centimetres.
static void FlatRoof(FMesh& Solid, const TArray<FVector2D>& P, double Z, FColor Color)
{
	// Clip clockwise ears. Integer cm coordinates make the signed areas exact.
	const auto Side = [](FVector2D A, FVector2D B, FVector2D C)
	{
		return (B.X - A.X) * (C.Y - A.Y) - (B.Y - A.Y) * (C.X - A.X);
	};
	TArray<int32, TInlineAllocator<32>> Loop;
	Loop.Reserve(P.Num());
	for (int32 I = 0; I < P.Num(); ++I)
	{
		Loop.Add(I);
	}
	int32 I = 0;
	int32 Skipped = 0;
	while (Loop.Num() >= 3 && Skipped < Loop.Num())
	{
		const int32 Count = Loop.Num();
		const int32 Prev = I == 0 ? Count - 1 : I - 1;
		const int32 Next = I + 1 == Count ? 0 : I + 1;
		const FVector2D A = P[Loop[Prev]], B = P[Loop[I]], C = P[Loop[Next]];
		const double Area = Side(A, B, C);
		bool bBlocked = Area > 0;
		if (Area < 0)
		{
			for (int32 J = 0; J < Count; ++J)
			{
				if (J == Prev || J == I || J == Next)
				{
					continue;
				}
				const FVector2D V = P[Loop[J]];
				if (Side(A, B, V) <= 0 && Side(B, C, V) <= 0 && Side(C, A, V) <= 0)
				{
					bBlocked = true;
					break;
				}
			}
		}
		if (bBlocked)
		{
			I = Next;
			++Skipped;
			continue;
		}
		if (Area < 0)
		{
			Solid.Tri(FVector(A, Z), FVector(B, Z), FVector(C, Z), Color);
		}
		Loop.RemoveAt(I, 1, EAllowShrinking::No);
		I = I > 0 ? I - 1 : Loop.Num() - 1;
		Skipped = 0;
	}
}

static void Building(FMesh& Solid, FMesh& Detail, const TArray<FVector2D>& P,
	double HeightCm, const FGround& Ground, uint32 Seed)
{
	const int32 N = P.Num();
	if (N < 3 || HeightCm <= 0)
	{
		return;
	}
	static const FColor Siding[] = {
		FColor(255, 233, 185), FColor(99, 207, 194), FColor(255, 152, 134),
		FColor(249, 192, 94), FColor(255, 242, 206), FColor(150, 209, 228),
		FColor(241, 178, 197), FColor(178, 219, 165)
	};
	static const FColor Roofing[] = {
		FColor(67, 91, 115), FColor(178, 77, 59), FColor(42, 109, 116), FColor(86, 83, 108)
	};
	const FColor Wall = Siding[Seed % 8];
	const FColor Roof = Roofing[(Seed >> 5) % 4];
	const FColor Ink(31, 49, 65), Trim(255, 249, 224), Glass(89, 191, 209);
	const auto Shade = [](FColor C, int32 Light)
	{
		return FColor(uint8(C.R * Light / 100), uint8(C.G * Light / 100), uint8(C.B * Light / 100));
	};

	// Facades and entrances are an interpretation. PFB1 supplies only footprint and height.
	double Low = Ground.Z(P[0]), High = Low;
	double Longest = 0;
	int32 Front = 0;
	bool bGable = N == 4 && HeightCm >= 330 && HeightCm <= 700;
	for (int32 I = 0; I < N; ++I)
	{
		const double Z = I == 0 ? Low : Ground.Z(P[I]);
		Low = FMath::Min(Low, Z);
		High = FMath::Max(High, Z);
		const FVector2D D = P[(I + 1) % N] - P[I];
		const double LengthSq = D.SizeSquared();
		if (LengthSq > Longest)
		{
			Longest = LengthSq;
			Front = I;
		}
		if (bGable)
		{
			const FVector2D E = P[(I + 3) % 4] - P[I];
			const double Dot = FVector2D::DotProduct(D, E);
			bGable = LengthSq >= 360 * 360 && LengthSq <= 2750 * 2750
				&& Dot * Dot < .015 * LengthSq * E.SizeSquared();
		}
	}
	const double Top = High + HeightCm;
	const double Eave = bGable ? Top - FMath::Min(155., HeightCm * .23) : Top;
	if (bGable)
	{
		const FVector A(P[Front], Eave), B(P[(Front + 1) % N], Eave);
		const FVector C(P[(Front + 2) % N], Eave), D(P[(Front + 3) % N], Eave);
		const FVector R((P[(Front + 1) % N] + P[(Front + 2) % N]) * .5, Top);
		const FVector L((P[(Front + 3) % N] + P[Front]) * .5, Top);
		Solid.Quad(A, B, R, L, Roof);
		Solid.Quad(C, D, L, R, Shade(Roof, 77));
		Solid.Tri(B, C, R, Trim);
		Solid.Tri(D, A, L, Trim);
	}
	else
	{
		FlatRoof(Solid, P, Top, Roof);
	}

	// Spend the detail budget on the entrance and broad walls. Limit glass bands
	// independently of actual storey count on towers and large irregular footprints.
	int32 SideBudget = HeightCm > 1250 ? 6 : 3;
	for (int32 Step = 0; Step < N; ++Step)
	{
		const int32 I = (Front + Step) % N;
		const FVector2D A = P[I], B = P[(I + 1) % N], D = B - A;
		const int32 Light = FMath::Abs(D.X) > FMath::Abs(D.Y)
			? (D.X > 0 ? 100 : 82) : (D.Y > 0 ? 73 : 92);
		Solid.Quad(FVector(A, Low - 40), FVector(B, Low - 40),
			FVector(B, Eave), FVector(A, Eave), Shade(Wall, Light));
		if ((Step > 0 && SideBudget == 0) || HeightCm < 235 || D.SizeSquared() < 285 * 285)
		{
			continue;
		}
		const double Width = D.Size();
		const FVector2D Along = D / Width, Out(-Along.Y, Along.X), Mid = (A + B) * .5;
		const auto At = [&](double X, double Z, double Depth)
		{
			return FVector(Mid + Along * X + Out * Depth, Z);
		};
		const auto Strip = [&](double X, double Half, double Bottom, double Cap, double Depth, FColor Color)
		{
			Detail.Quad(At(X - Half, Bottom, Depth), At(X + Half, Bottom, Depth),
				At(X + Half, Cap, Depth), At(X - Half, Cap, Depth), Color);
		};
		const double Base = Ground.Z(Mid);
		if (Eave - Base < 225)
		{
			continue;
		}
		if (Step == 0)
		{
			Strip(0, Width * .5, Eave - 22, Eave, 5, Ink);
			Strip(0, 67, Base - 8, Base + 220, 5, Trim);
			Strip(0, 53, Base - 8, Base + 207, 9, Ink);
			Strip(0, 38, Base + 104, Base + 187, 12, Glass);
			if (Width >= 625)
			{
				for (int32 Sign : {-1, 1})
				{
					const double X = Sign * Width * .30;
					const double Half = FMath::Min(145., Width * .12);
					Strip(X, Half + 11, Base + 73, Base + 211, 5, Ink);
					Strip(X, Half, Base + 85, Base + 199, 9, Glass);
				}
			}
			if (Width >= 670 && HeightCm <= 610 && Eave - Base >= 323 && (Seed & 3) != 0)
			{
				// Folded paper canopy, light gable and two slender porch posts.
				const double Z = Base + 236;
				for (int32 Sign : {-1, 1})
				{
					Strip(Sign * 101., 9, Base - 9, Z, 92, Trim);
				}
				Detail.Tri(At(-135, Z, 92), At(135, Z, 92), At(0, Z + 65, 92), Trim);
				Detail.Quad(At(-143, Z - 4, 104), At(0, Z + 66, 104), At(0, Z + 66, 0), At(-143, Z - 4, 0), Roof);
				Detail.Quad(At(0, Z + 66, 104), At(143, Z - 4, 104), At(143, Z - 4, 0), At(0, Z + 66, 0), Shade(Roof, 78));
			}
		}
		else
		{
			--SideBudget;
			Strip(0, Width * .32, Base + 81, Base + 207, 5, Shade(Glass, 61));
		}
		const int32 Rows = FMath::Clamp(int32((Eave - Base) / 295.), 1, 7);
		const double Floor = (Eave - Base) / Rows;
		for (int32 Row = 1; Row < Rows; ++Row)
		{
			Strip(0, Width * .41, Base + Floor * (Row + .19), Base + Floor * (Row + .74), 5,
				Row % 2 ? Shade(Glass, 55) : Shade(Glass, 68));
		}
	}
}
