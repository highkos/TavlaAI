using System;

namespace Backgammon.Core
{
    /// <summary>
    /// F8-31: tahtanin <b>yapisal</b> fazi. <see cref="GamePhase"/> oyun akisini anlatir; bu enum
    /// tahtadaki tas dagilimini anlatir ve <b>perspektiften bagimsizdir</b>.
    /// </summary>
    public enum BoardPhase : byte
    {
        /// <summary>Temas var (bar disinda).</summary>
        Contact = 0,

        /// <summary>Temas yok: iki taraf da birbirinin onunden gecmis.</summary>
        Race = 1,

        /// <summary>En az bir tarafin barinda tas var.</summary>
        Bar = 2,
    }

    /// <summary>
    /// F8-31: <see cref="BoardPhase"/> siniflandiricisi.
    /// </summary>
    /// <remarks>
    /// <para>
    /// Python tarafindaki <c>er_harness.classify_phase</c> ile <b>ayni</b> tanim: once bar, sonra
    /// <see cref="BackgammonVectorizer.IsContact"/> <c>false</c> ise yaris, aksi halde temas.
    /// <c>bearoff</c>/<c>closed</c> alt durumlari burada ayri tutulmaz: ikisi de
    /// <see cref="BackgammonVectorizer.IsContact"/> sonucuna gore temas veya yarisa duser.
    /// </para>
    /// <para>
    /// <b>Yaris kapali bir kumedir.</b> Temassiz bir tahtada tas ilerletmek temasi geri getiremez
    /// (aktif oyuncunun en uzak tasi yalnizca yaklasir, rakibinki yalnizca uzaklasir), bu yuzden bir
    /// yaris pozisyonunun <b>tum</b> afterstate'leri de yaristir. Bu ozellik, afterstate basina
    /// siniflandirmayi pozisyon basina siniflandirmayla <b>esdeger</b> kilar.
    /// </para>
    /// </remarks>
    public static class BoardPhaseClassifier
    {
        /// <summary>Tahtayi siniflandirir.</summary>
        /// <exception cref="ArgumentException">Tahta <see cref="AfterStateList.BoardSize"/> hane degil.</exception>
        public static BoardPhase Classify(ReadOnlySpan<sbyte> board)
        {
            if (board.Length != AfterStateList.BoardSize)
            {
                throw new ArgumentException(
                    "Tahta " + AfterStateList.BoardSize + " hane olmali: " + board.Length, nameof(board));
            }

            if (board[0] > 0 || board[25] < 0)
            {
                return BoardPhase.Bar;
            }

            return BackgammonVectorizer.IsContact(board) ? BoardPhase.Contact : BoardPhase.Race;
        }

        /// <summary>Tahta saf yaris mi (bar yok, temas yok)?</summary>
        public static bool IsRace(ReadOnlySpan<sbyte> board)
        {
            return Classify(board) == BoardPhase.Race;
        }
    }
}