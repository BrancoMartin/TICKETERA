import type { GetServerSideProps } from "next";

/** Legacy single-event checkout: purchases now start from each event page. */
export const getServerSideProps: GetServerSideProps = async () => ({
  redirect: { destination: "/#eventos", permanent: false },
});

export default function LegacyCheckoutRedirect() {
  return null;
}
