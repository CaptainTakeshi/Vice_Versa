// Included inside PaperFL. Split a convex strip at grid lines and at the terrain
// diagonals (x-y = k*3200). Each resulting polygon lies on one ground triangle.
static void RoadPatch(FMesh& Mesh, const FGround& Ground, const FVector2D* V, int32 Count,
                      FColor Ink, double Lift, int32 Axis = 0)
{
    if (Count < 3) return;
    constexpr double Eps = 0.00001;
    for (; Axis < 3; ++Axis)
    {
        const auto Coord = [Axis](FVector2D Point)
        {
            return Axis == 0 ? Point.X : Axis == 1 ? Point.Y : Point.X - Point.Y;
        };
        double Lo = Coord(V[0]), Hi = Lo;
        for (int32 I = 1; I < Count; ++I)
        {
            const double S = Coord(V[I]);
            Lo = FMath::Min(Lo, S);
            Hi = FMath::Max(Hi, S);
        }
        const double Cut = FMath::FloorToDouble((Lo + Hi) / (2.0 * GridSpacingCm) + 0.5) * GridSpacingCm;
        if (Cut <= Lo + Eps || Cut >= Hi - Eps)
        {
            continue;
        }

        // A quad can gain at most two corners per axis in this convex clipping.
        FVector2D Low[12], High[12];
        int32 NLow = 0, NHigh = 0;
        for (int32 I = 0; I < Count; ++I)
        {
            const FVector2D A = V[I], B = V[(I + 1) % Count];
            const double Da = Coord(A) - Cut, Db = Coord(B) - Cut;
            if (Da <= Eps) Low[NLow++] = A;
            if (Da >= -Eps) High[NHigh++] = A;
            if ((Da < -Eps && Db > Eps) || (Da > Eps && Db < -Eps))
            {
                const FVector2D Hit = A + (B - A) * (Da / (Da - Db));
                Low[NLow++] = High[NHigh++] = Hit;
            }
        }
        RoadPatch(Mesh, Ground, Low, NLow, Ink, Lift, Axis);
        RoadPatch(Mesh, Ground, High, NHigh, Ink, Lift, Axis);
        return;
    }

    const auto Raise = [&Ground, Lift](FVector2D XY)
    {
        return FVector(XY.X, XY.Y, Ground.Z(XY) + Lift);
    };
    const FVector A = Raise(V[0]);
    FVector B = Raise(V[1]);
    const auto SignedArea = [&A](const FVector& U, const FVector& Vtx)
    {
        return (U.X - A.X) * (Vtx.Y - A.Y) - (Vtx.X - A.X) * (U.Y - A.Y);
    };
    if (Count == 4)
    {
        const FVector C = Raise(V[2]), D = Raise(V[3]);
        const double First = SignedArea(B, C), Second = SignedArea(C, D);
        if (First < -0.01 && Second < -0.01)
        {
            Mesh.Quad(A, B, C, D, Ink);
            return;
        }
        if (First > 0.01 && Second > 0.01)
        {
            Mesh.Quad(A, D, C, B, Ink);
            return;
        }
    }
    for (int32 I = 2; I < Count; ++I)
    {
        const FVector C = Raise(V[I]);
        const double Area = SignedArea(B, C);
        if (Area < -0.01) Mesh.Tri(A, B, C, Ink);
        else if (Area > 0.01) Mesh.Tri(A, C, B, Ink);
        B = C;
    }
}

// PFS1 stores full widths and local XY in centimetres. Signed levels describe
// order only. Draping unbroken decks avoids disconnected ramps or tunnel mouths
// where there is no measured road height, cut or underpass in the ground data.
static void Road(FMesh& Solid, FMesh& Detail, const TArray<FVector2D>& P,
                 double WidthCm, uint8 Kind, uint8 Flags, const FGround& Ground)
{
    const bool bBridge = (Flags & 1) != 0;
    const bool bTunnel = (Flags & 2) != 0;
    const bool bInferred = (Flags & 4) != 0;
    const int32 Level = (Flags & 128) ? ((Flags >> 3) & 15) - 5 : 0;
    const bool bHighway = Kind == 4;
    const bool bStripe = bHighway && WidthCm >= 800.0 && !bTunnel;
    const bool bPaint = Kind == 2;
    // Collision follows the continuous ground. Keep real carriageways and bridge
    // paths solid too, so a missing shoreline triangle cannot drop the player.
    FMesh& Deck = (Kind == 0 || bHighway || (bBridge && !bPaint)) ? Solid : Detail;
    const FColor Ink = Kind == 1 ? FColor(251, 230, 206) :
                       Kind == 3 ? FColor(58, 171, 151) :
                       bTunnel ? FColor(72, 74, 91) : FColor(83, 85, 105);
    const FColor StripeInk(243, 214, 141);
    const double Order = FMath::Clamp(Level, -2, 2) * 0.05;
    const double Lift = bInferred ? 3.2 : Kind == 1 ? 4.0 : Kind == 3 ? 4.2 :
                        bTunnel ? 2.8 : (bBridge ? 3.8 : 3.65) + Order;
    const double Half = WidthCm * 0.5;
    double Run = 0.0;
    FVector2D PreviousNormal(0.0, 0.0);
    for (int32 I = 1; I < P.Num(); ++I)
    {
        const FVector2D A = P[I - 1], B = P[I];
        const double Length = (B - A).Size();
        if (Length < 0.1) continue;
        const FVector2D Along = (B - A) / Length;
        const FVector2D Normal(-Along.Y, Along.X);
        const auto Strip = [&](FMesh& Target, FVector2D Start, FVector2D End,
                               double HalfWidth, FColor Color, double Height)
        {
            const FVector2D Offset = Normal * HalfWidth;
            const FVector2D Corners[] = {Start + Offset, End + Offset, End - Offset, Start - Offset};
            RoadPatch(Target, Ground, Corners, 4, Color, Height);
        };
        if (bPaint)
        {
            // Bar spacing follows arc length across bends in a mapped crossing.
            constexpr double Pitch = 90.0;
            for (double D = -FMath::Fmod(Run, Pitch); D < Length; D += Pitch)
            {
                const double Start = FMath::Max(0.0, D);
                const double End = FMath::Min(Length, D + 45.0);
                if (End - Start > 0.1)
                {
                    Strip(Detail, A + Along * Start, A + Along * End, Half, FColor(255, 251, 223), 4.5);
                }
            }
            Run += Length;
            continue;
        }

        // Small end overlap closes seams between independent source records.
        const double Cap = FMath::Min(80.0, Half * 0.3);
        Strip(Deck, I == 1 ? A - Along * Cap : A, I == P.Num() - 1 ? B + Along * Cap : B,
              Half, Ink, Lift);
        if (bStripe) Strip(Detail, A, B, 11.0, StripeInk, Lift + 0.2);

        // Fill the outside of a bend with a bevel. No long miter spikes at
        // hairpins or very short source segments.
        const double Turn = PreviousNormal.X * Normal.Y - PreviousNormal.Y * Normal.X;
        if (FMath::Abs(Turn) > 0.00001)
        {
            const double Side = Turn > 0.0 ? -1.0 : 1.0;
            const auto Bevel = [&](FMesh& Target, double HalfWidth, FColor Color, double Height)
            {
                const FVector2D Corners[] = {A, A + PreviousNormal * (Side * HalfWidth),
                                              A + Normal * (Side * HalfWidth)};
                RoadPatch(Target, Ground, Corners, 3, Color, Height);
            };
            Bevel(Deck, Half, Ink, Lift);
            if (bStripe) Bevel(Detail, 11.0, StripeInk, Lift + 0.2);
        }
        PreviousNormal = Normal;
    }
}
